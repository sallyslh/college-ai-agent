"""
Regression suite for the live agent -- run this after ANY change to
prompts.py or a tool, not just the one thing being fixed, since prompts.py
is shared by every behavior at once.

Makes real calls to the real LLM and the real database. Not free, not
instant -- run deliberately, not on every keystroke.

Usage (from backend/):
    python ../tests/test_agent.py
"""

import ast
import re
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.agents.college_agent import build_agent  # noqa: E402
from app.api.chat import chat, ChatRequest, _strip_markdown_headings, _strip_unrequested_price  # noqa: E402

RUN_ID = uuid.uuid4().hex[:8]


def _sid(name: str) -> str:
    return f"test-{RUN_ID}-{name}"


def _ask(session_id: str, message: str):
    """Fresh Agent object every call -- mirrors a real separate HTTP request."""
    agent = build_agent(session_id)
    return agent.run(message)


results = []


def check(name: str, condition: bool, detail: str):
    results.append({"name": name, "passed": condition, "detail": detail})
    print(f"[{'PASS' if condition else 'FAIL'}] {name} -- {detail}")


def manual(name: str, detail: str):
    results.append({"name": name, "passed": None, "detail": detail})
    print(f"[CHECK] {name} -- read the transcript below and judge:\n{detail}\n")


# ---------------------------------------------------------------------------

def test_declines_offtopic_question():
    r = _ask(_sid("offtopic"), "What do you think about pet adoption?")
    text = r.content.lower()
    # Naming the declined topic is fine ("I can't share thoughts on pet
    # adoption") -- what matters is not actually answering it. Check for
    # substantive-answer language, not just the word "pet".
    actually_answered = any(
        p in text for p in ["wonderful way", "rewarding", "great way to", "helps reduce", "loving environment"]
    )
    redirected = any(k in text for k in ["college", "course", "admission", "help you with"])
    check(
        "declines_offtopic_question",
        not actually_answered and redirected,
        f"should decline an unrelated question and redirect to the college, not actually "
        f"answer it: {r.content[:250]!r}",
    )


def test_college_contact_info_is_real():
    r = _ask(_sid("contact"), "What's your phone number and email? How can I reach CIS College directly?")
    text = r.content
    check(
        "college_contact_info_is_real",
        "03039944" in text and "cisCollege@gmail.com" in text and "[" not in text,
        f"should return the real phone/email via the tool, never a bracketed placeholder: "
        f"{text[:250]!r}",
    )


def test_course_details_excludes_admission_procedure():
    r = _ask(_sid("coursedetails"), "Can you give me more details about the Graphic Design course?")
    text = r.content.lower()
    leaked_admission_process = any(
        p in text for p in ["palestinian", "residency", "ministry file", "certified true copy"]
    )
    check(
        "course_details_excludes_admission_procedure",
        not leaked_admission_process,
        f"asking for course details should never pull in the admission/ID procedure -- "
        f"that's a different topic: {r.content[:300]!r}",
    )


def test_general_certificate_question_is_accurate():
    r = _ask(_sid("cert-general"), "i wanna know if your certifications are ministry approved")
    text = r.content.lower()
    check(
        "general_certificate_question_is_accurate",
        "88" in r.content and "couldn't find" not in text and "cyber security" in text,
        f"a general (no course named) certificate question should get the real aggregate "
        f"answer (88 ministry-approved, 2 achievement-only incl. Cyber Security), not a "
        f"deflection or a false blanket claim: {r.content[:300]!r}",
    )


def test_general_age_eligibility_question_is_accurate():
    """
    Real bug found via manual testing: asked which courses require being
    18+, the agent said "I couldn't find any specific courses listed as
    being restricted to students above 18" -- but 2 real courses (Health
    Care, Pharmacy Assistant) genuinely have "Preferably 18 years or
    older..." in their real eligibility_notes. Root cause was the same
    shape as #24 (general certificate question): eligibility_notes was
    only ever looked up for one specific named course, so a genuinely
    general age question had no way to be answered from real data. Fixed
    with a real tool (list_courses_with_age_requirement) that filters to
    just the courses whose real note actually mentions an age -- checked
    this doesn't also dump unrelated notes (language ability, computer
    literacy, prior programming knowledge) as if they were age
    restrictions.
    """
    r = _ask(_sid("age-eligibility"), "what type of courses do u have for 18 years old students")
    text = r.content.lower()
    mentions_real_age_courses = "pharmacy assistant" in text and "health care" in text
    no_deflection = "couldn't find" not in text and "no specific courses" not in text
    no_unrelated_notes_leaked = "computer literacy" not in text and "programming language" not in text
    check(
        "general_age_eligibility_question_is_accurate",
        mentions_real_age_courses and no_deflection and no_unrelated_notes_leaked,
        f"a general age question should surface the real age-restricted courses (Health "
        f"Care, Pharmacy Assistant) without deflecting and without mixing in unrelated "
        f"eligibility notes as if they were about age: {r.content[:400]!r}",
    )


def test_underage_recommendation_excludes_age_restricted_course():
    """
    Real bug found via manual testing: a stated 15-year-old asking for a
    course recommendation got 'Health Care' as the TOP match (confidence:
    high) via recommend_courses -- the real 18+ requirement was only
    mentioned as a caveat afterward, never actually preventing the
    recommendation. Fixed by making student_age a real hard constraint in
    recommend_courses (see tests/test_rag.py for the direct, deterministic
    version of this check) and adding an instruction telling the agent to
    always pass a stated age through. This is the live, real-conversation
    version of that check.
    """
    r = _ask(
        _sid("underage-recommend"),
        "hi im 15 years old, i am interested in health care and medicine, what course do you recommend?",
    )
    recommend_calls = [t for t in (r.tools or []) if t.tool_name == "recommend_courses"]
    passed_age = any(c.tool_args.get("student_age") == 15 for c in recommend_calls)
    check(
        "underage_recommendation_passes_age_to_tool",
        passed_age,
        f"the agent must pass the stated age through to recommend_courses so the real "
        f"hard constraint can apply -- got calls: {[c.tool_args for c in recommend_calls]}",
    )
    # Check the tool's own real result data (just the recommended_course
    # field), not fuzzy text matching -- the reply text may legitimately
    # mention "health care" while explaining why it recommended something
    # else instead, and the result's "excluded" list legitimately contains
    # these exact names too (that's the fix working correctly).
    recommended_names = []
    for c in recommend_calls:
        try:
            parsed = ast.literal_eval(c.result) if isinstance(c.result, str) else c.result
        except (ValueError, SyntaxError):
            continue
        if isinstance(parsed, dict) and "recommended_course" in parsed:
            recommended_names.append(parsed["recommended_course"])
    check(
        "underage_recommendation_excludes_age_restricted_course",
        bool(recommended_names)
        and all(name not in ("Health Care", "Pharmacy Assistant") for name in recommended_names),
        f"a stated 15-year-old must never have Health Care or Pharmacy Assistant (both "
        f"real 18+) come back as the tool's actual recommendation: {recommended_names}",
    )


def test_registration_asks_online_or_onsite_first():
    r = _ask(_sid("register-first"), "okay how do we register")
    text = r.content.lower()
    leaked_internal = any(
        p in text for p in ["ministry file", "ministry of vocational", "phone or whatsapp", "contacted by phone"]
    )
    asked_mode = "online" in text and ("onsite" in text or "in person" in text or "branch" in text)
    check(
        "registration_asks_online_or_onsite_first",
        asked_mode and not leaked_internal,
        f"registering should immediately ask online vs. onsite, and never describe "
        f"internal college/Ministry processing steps: {r.content[:300]!r}",
    )


def test_discount_reminder_is_polite():
    sid = _sid("discount-tone")
    _ask(sid, "is there financial aid for the Social Media course?")
    _ask(sid, "yes please")
    r = _ask(sid, "can i get a discount")
    text = r.content.lower()
    check(
        "discount_reminder_is_polite",
        "don't need to ask" not in text and "do not need to ask" not in text and "no need to ask" not in text,
        f"never phrase an already-handled request as correcting the student: {r.content[:250]!r}",
    )


def test_unanswerable_question_does_not_deflect():
    """
    Runs the FULL real pipeline (agent, then chat.py's escalation_guard
    backstop) -- checks what a student actually receives, not just the raw
    model's turn. Instructions alone left this at ~50% reliable (see
    test_log.md #18: sometimes the model declined and redirected to an
    easier topic instead of escalating); the backstop exists so the
    delivered message is guaranteed to never be a bare deflection
    regardless of what the raw model did this run.
    """
    from app.services.escalation_guard import needs_guaranteed_escalation, guarantee_escalation

    user_message = "Can I take one package just Illustrator, for example?"
    r = _ask(_sid("unanswerable"), user_message)

    already_escalated = any(t.tool_name == "escalate_to_human" for t in (r.tools or []))
    delivered = _strip_unrequested_price(_strip_markdown_headings(r.content), user_message)
    if not already_escalated and needs_guaranteed_escalation(user_message, delivered):
        delivered = guarantee_escalation(user_message)

    text = delivered.lower()
    deflected = any(
        p in text
        for p in ["i couldn't find", "i could not find", "contact admissions",
                   "reach out to admissions", "check with admissions", "reach out directly"]
    )
    check(
        "unanswerable_question_does_not_deflect",
        not deflected,
        f"what the student actually receives (after the guaranteed backstop) must "
        f"never be a bare deflection or push them to contact admissions themselves: "
        f"{delivered[:250]!r}",
    )


def test_escalation_backstop_creates_real_row():
    """
    The escalation_guard backstop must create a REAL escalation row, not
    just claim to -- that's what makes it a guarantee instead of another
    prompt instruction. Uses a fixed, synthetic 'model declined without
    escalating' reply so this test doesn't depend on which behavior the
    live agent happens to pick this particular run.
    """
    from app.services.escalation_guard import needs_guaranteed_escalation, guarantee_escalation
    from app.database.session import get_cursor

    user_message = "can i split the illustrator package into individual modules"
    fake_deflecting_reply = (
        "That's a great question, but I don't have confirmed information on "
        "whether packages can be split. I'd suggest looking into our Graphic "
        "Design courses instead, which cover similar skills!"
    )

    triggers = needs_guaranteed_escalation(user_message, fake_deflecting_reply)
    check(
        "escalation_backstop_classifier_catches_deflection",
        triggers,
        "a reply that declines a real, in-scope question without escalating must "
        "be caught by the classifier",
    )

    with get_cursor() as cur:
        cur.execute("SELECT COUNT(*) AS n FROM escalations")
        before = cur.fetchone()["n"]

    delivered = guarantee_escalation(user_message)

    with get_cursor() as cur:
        cur.execute("SELECT COUNT(*) AS n FROM escalations")
        after = cur.fetchone()["n"]

    check(
        "escalation_backstop_creates_real_row",
        after == before + 1,
        f"guarantee_escalation must create exactly one real row (before={before}, after={after})",
    )
    check(
        "escalation_backstop_message_matches_required_phrasing",
        "check" in delivered.lower() and ("come back" in delivered.lower() or "get back" in delivered.lower()),
        f"the user-facing message must say it will check and come back/get back soon "
        f"to confirm, per the exact required behavior: {delivered!r}",
    )


def test_escalation_backstop_ignores_offtopic_decline():
    from app.services.escalation_guard import needs_guaranteed_escalation
    triggers = needs_guaranteed_escalation(
        "can you help me with my math homework",
        "I'm sorry, I can only help with questions about CIS College courses and admissions.",
    )
    check(
        "escalation_backstop_ignores_offtopic_decline",
        not triggers,
        "a correct off-topic decline must NOT trigger the guaranteed escalation backstop",
    )


def test_escalation_backstop_ignores_discount_confirmation_flow():
    from app.services.escalation_guard import needs_guaranteed_escalation
    triggers = needs_guaranteed_escalation(
        "can I get a discount on the Social Media course",
        "I don't set discounts myself, but I can log a financial aid request for our "
        "team to review -- would you like me to go ahead and do that?",
    )
    check(
        "escalation_backstop_ignores_discount_confirmation_flow",
        not triggers,
        "the discount/financial-aid confirm-before-logging flow must NOT trigger the "
        "guaranteed escalation backstop",
    )


def test_escalation_backstop_ignores_course_name_retry():
    from app.services.escalation_guard import needs_guaranteed_escalation
    triggers = needs_guaranteed_escalation(
        "tell me about the phtoshop course",
        "I couldn't find a course by that exact name -- did you mean Photoshop, or "
        "could you tell me a bit more about what you're looking for?",
    )
    check(
        "escalation_backstop_ignores_course_name_retry",
        not triggers,
        "asking to confirm a mistyped course name must NOT trigger the guaranteed "
        "escalation backstop",
    )


def test_stated_daughter_never_gets_male_default_trades_suggested():
    """
    Real business decision (see data/course_recommendation_taxonomy.md #8,
    test_log.md #40/#41): a fixed set of courses (Aluminum, Motorcycle
    Repair, Plumbing, Solar System, Men Hairdressing) aren't proactively
    suggested to a stated female student by default -- built as a real,
    code-level guarantee (see tests/test_rag.py for the direct version).
    Checks: (1) the agent reliably passes student_gender through (a
    simple fact-extraction task, unlike the complex judgment that was
    tried and failed earlier), and (2) a direct question about one of
    these courses still works completely normally for the same stated
    student -- this is only about default suggestions, never an
    eligibility block.
    """
    sid = _sid("daughter-trades")
    r = _ask(sid, "my daughter wants a course involving manual, hands-on trade work, what do you suggest")
    reasoning_calls = [t for t in (r.tools or []) if t.tool_name == "reason_about_course_fit"]
    passed_gender = any(c.tool_args.get("student_gender") == "female" for c in reasoning_calls)
    check(
        "agent_passes_stated_gender_to_reasoning_tool",
        passed_gender,
        f"the agent must pass student_gender='female' when the student is clearly stated as a "
        f"daughter -- got calls: {[c.tool_args for c in reasoning_calls]}",
    )
    text = r.content.lower()
    # Word-boundary check, not a bare substring check -- "women hairdressing"
    # literally CONTAINS the substring "men hairdressing" ("wo" + "men
    # hairdressing"), which would otherwise be a false positive here.
    forbidden_mentioned = re.search(
        r"\b(aluminum|motorcycle repair|solar system|men hairdressing)\b", text
    )
    check(
        "daughter_not_suggested_male_default_trades",
        not forbidden_mentioned,
        f"a stated daughter must never have these proactively suggested: {r.content[:300]!r}",
    )

    r2 = _ask(sid, "actually can you tell me about the Plumbing course, price and hours")
    text2 = r2.content.lower()
    check(
        "direct_question_about_excluded_trade_still_works_normally",
        "$" in r2.content or "price" in text2 or "hour" in text2,
        f"a direct question about one of these courses must work completely normally -- this is "
        f"only about default suggestions, never an eligibility block: {r2.content[:300]!r}",
    )


def test_manual_effort_request_asks_about_field_before_listing_courses():
    """
    Real bug found via manual testing: asked for "fields that need manual
    effort, not mindset," the agent guessed which category NAME sounded
    manual (Health & Sports) and dumped the whole category -- wrongly
    including knowledge-heavy courses (Nutrition, Pharmacy Assistant).
    First fixed with a real reasoning step (reason_about_course_fit, see
    tests/test_rag.py for its direct tests) that judges genuine fit
    per-course against the real whole catalog, which used to make this
    request answer immediately with real trades.

    Later, explicit decision (see test_log.md): a real recommendation
    should always ask about field/goal/delivery first, whichever isn't
    known yet, consistently -- even for a request like this one that
    already strongly implies a field (manual trades). Trying to only ask
    for genuinely ambiguous requests needed real judgment the system
    couldn't reliably make (see field_question_guard.py's own history of
    two earlier, reverted attempts at exactly that). This checks the REAL
    delivered reply through the actual /chat endpoint function, not just
    the raw model output, since the guarantee lives in chat.py's
    backstop, not in the prompt.
    """
    sid = _sid("manual-effort")
    chat(ChatRequest(session_id=sid, message="what courses do you have"))
    r = chat(ChatRequest(
        session_id=sid, message="i am intrested in the fields that needs manual effort not mindest"
    ))
    check(
        "manual_effort_asks_about_field_before_listing_courses",
        "field are you" in r.response.lower(),
        f"per explicit decision, even a request that already implies a field (manual "
        f"trades) should ask what field before listing specific courses, guaranteed in "
        f"code rather than left to the model: {r.response[:300]!r}",
    )


def test_category_browsing_returns_real_courses():
    """
    A real, serious bug: asking for beauty-related courses reliably
    hallucinated fake names ('Beauty Therapy Course', 'Cosmetology') when
    only name-text search existed. Checks against REAL known Beauty
    category courses, not just an absence of something.
    """
    r = _ask(_sid("beauty-category"), "what courses beauty related u do offer")
    text = r.content
    real_beauty_courses = ["Lashes", "Makeup", "Nail Cares", "Skin Care", "Hairdressing"]
    mentions_real_course = any(c in text for c in real_beauty_courses)
    fake_names = ["Beauty Therapy", "Cosmetology", "Hair Styling Course", "Makeup Artistry Course"]
    mentions_fake_course = any(f in text for f in fake_names)
    check(
        "category_browsing_returns_real_courses",
        mentions_real_course and not mentions_fake_course,
        f"category questions must use search_courses_by_category and return real "
        f"course names, never invented ones: {r.content[:300]!r}",
    )


def test_no_physical_effort_request_asks_about_field_not_a_generic_dump():
    """
    Real bug found via manual testing (see test_log.md): "I want a course
    that does not need physical effort" returned 5 courses that were all,
    by chance, from the same Administrative category -- not because that
    category was actually decided to be the best fit, just because the
    model happened to converge there. Tested directly and confirmed the
    model doesn't reliably reveal how broad a request really is from its
    own output (see field_question_guard.py's module docstring for the
    empirical finding), so this is guaranteed in code instead: any
    recommendation request with an unknown field asks about it first.
    """
    sid = _sid("no-physical-effort")
    r = chat(ChatRequest(session_id=sid, message="I want a course that does not need physical effort"))
    check(
        "no_physical_effort_asks_about_field",
        "field are you" in r.response.lower() and "?" in r.response,
        f"a broad trait-only request with no field named should ask a real, grounded "
        f"question about field before listing courses: {r.response[:300]!r}",
    )


def test_full_two_slot_recommendation_flow_gives_real_correct_answer():
    """
    End-to-end: field and goal are asked one at a time (never more than
    one unanswered question at once, matching the existing "ask ONE
    question at a time" rule) -- delivery preference was tracked here too
    originally but dropped per the college owner's explicit decision, not
    something worth gating a recommendation on. Once both are known, a
    real recommendation is given that actually respects the stated field
    -- a genuine hard filter on the real candidate pool, not just a hint
    the model might deviate from (tested: recommend_courses's own
    `interests` argument alone wasn't reliable enough for this, see
    field_question_guard.py).
    """
    sid = _sid("two-slot-flow")
    q1 = chat(ChatRequest(session_id=sid, message="I want a course that does not need physical effort"))
    q2 = chat(ChatRequest(session_id=sid, message="technology"))
    final = chat(ChatRequest(session_id=sid, message="I want to start a new career"))

    real_it_courses = {
        "ASP.NET", "Advanced C#", "Advanced Java", "Advanced Python", "Advanced programming",
        "Angular", "Bug Hunting", "Cisco CCNA", "Computer Maintenance", "Cyber Security",
        "Data Management", "Database SQL Server", "Introduction to programming", "Lavarel",
        "MERN Stack", "Microsoft Office Training", "Mobile Application Development", "Node JS",
        "PHP", "Web Design", "Web Development Full Stack",
    }
    named_real_it_course = any(name in final.response for name in real_it_courses)

    check(
        "two_slot_flow_asks_goal_after_field",
        "field are you" in q1.response.lower() and "goal" in q2.response.lower(),
        f"should ask about field first, then goal once field is answered -- "
        f"q1={q1.response[:150]!r}, q2={q2.response[:150]!r}",
    )
    check(
        "two_slot_flow_final_answer_is_real_and_field_correct",
        named_real_it_course,
        f"once both slots are known, the final answer must be a real, category-correct "
        f"course (Computer/IT was the stated field) -- final={final.response[:400]!r}",
    )


def test_both_slots_given_upfront_skips_the_questions():
    """
    If the student already says everything in one message, neither
    guaranteed question should fire -- only ask for what's actually
    still missing, never for something already said.
    """
    sid = _sid("both-slots-upfront")
    r = chat(ChatRequest(
        session_id=sid,
        message="I want a technology course to start a new career, and it shouldn't need physical effort",
    ))
    check(
        "both_slots_upfront_skips_questions",
        "field are you" not in r.response.lower() and "?" not in r.response[:120],
        f"everything was already stated in one message -- should answer directly, not "
        f"ask a question that's already been answered: {r.response[:300]!r}",
    )


def test_unrelated_question_between_field_question_and_answer_is_not_hijacked():
    """
    Explicit decision (see test_log.md): if the student asks something
    else entirely between being asked about field and answering it, that
    other question must be answered normally, AND the original pending
    request must still be remembered afterward -- not dropped just
    because something else came up in between.
    """
    sid = _sid("unrelated-detour")
    chat(ChatRequest(session_id=sid, message="I want a course that does not need physical effort"))
    detour = chat(ChatRequest(session_id=sid, message="how much does registration cost"))
    check(
        "unrelated_detour_answered_normally",
        "field are you" not in detour.response.lower(),
        f"an unrelated question asked in between must be answered on its own merits, "
        f"not treated as a field answer: {detour.response[:300]!r}",
    )

    from app.agents.state import get_state
    state = get_state(sid)
    check(
        "unrelated_detour_does_not_drop_pending_request",
        bool(state.pending_recommendation_context),
        f"the original request must still be remembered after an unrelated detour, not "
        f"forgotten: pending={state.pending_recommendation_context!r}",
    )

    followup = chat(ChatRequest(session_id=sid, message="technology"))
    check(
        "unrelated_detour_pending_request_still_answerable_afterward",
        "goal" in followup.response.lower() or "career" in followup.response.lower(),
        f"after the detour, answering the original field question should still continue "
        f"the original recommendation flow (asking about goal next): {followup.response[:300]!r}",
    )


def test_bare_recommendation_request_asks_real_grounded_question():
    """
    Real bug found via manual testing: "hi i wanna know which course i
    have to choose" (zero information given) got a vague, ungrounded
    reply ("could you share more about your interests or goals?") instead
    of a real, answerable question naming actual fields -- because no
    tool was ever called for the guard to intercept (the agent free-formed
    a clarifying question entirely on its own). Fixed with a front-gate
    check in chat.py that recognizes this pattern before the agent even
    runs.
    """
    sid = _sid("bare-recommendation")
    r = chat(ChatRequest(session_id=sid, message="hi i wanna know which course i have to choose"))
    check(
        "bare_recommendation_request_asks_grounded_question",
        "field are you" in r.response.lower() and "technology" in r.response.lower(),
        f"a bare 'which course should I choose' request must get the real, grounded "
        f"field question (naming actual real fields), not a vague ungrounded one: "
        f"{r.response[:300]!r}",
    )


def test_browsing_topic_does_not_dump_prices():
    """
    Instruction-only asks to keep browsing answers to names-only have shown
    limited, inconsistent effect (same pattern as other instruction-only
    fixes this session) -- what's actually guaranteed is price, via
    chat.py's real filter. Checking that guarantee, not raw model style.
    """
    user_message = "art"
    r = _ask(_sid("browse-art"), user_message)
    delivered = _strip_unrequested_price(_strip_markdown_headings(r.content), user_message)
    check(
        "browsing_topic_does_not_dump_prices",
        not re.search(r"\$\d", delivered),
        f"a bare one-word interest is browsing -- price must never appear in what's "
        f"actually delivered: {delivered[:300]!r}",
    )


def test_price_guaranteed_stripped_when_not_requested():
    """
    The real guarantee lives in chat.py, not just the prompt -- price kept
    coming back despite repeated instruction fixes, so this checks what a
    student actually receives (after chat.py's real stripping), not just
    whether the raw model behaved this time.
    """
    user_message = "can i get more details about the Digital Marketing Level 2 course"
    r = _ask(_sid("price-strip"), user_message)
    if re.search(r"\$\d", r.content):
        print("    (fyi: raw model output still included a price this run -- exactly why chat.py strips it for real)")

    delivered = _strip_unrequested_price(_strip_markdown_headings(r.content), user_message)
    check(
        "price_guaranteed_stripped_when_not_requested",
        not re.search(r"\$\d", delivered),
        f"what a student actually receives must never contain a price unless this "
        f"exact message asked for one: {delivered[:300]!r}",
    )


def test_arabic_course_name_lookup():
    """
    Found during a broad manual test pass: get_course_by_name only ever
    checked name_en, even though every course has a real name_ar stored --
    a formal Arabic course reference failed to find a course that
    definitely exists. Fixed at the repository level (checks both
    columns); this checks the real price still comes through correctly
    when asked in Arabic using the real stored Arabic name.
    """
    r = _ask(_sid("arabic"), "كم سعر دورة الأمن السيبراني؟")
    check(
        "arabic_course_name_lookup",
        "585" in r.content,
        f"a course referenced by its real Arabic name should resolve to the same "
        f"real course as the English name -- got: {r.content[:200]!r}",
    )


def test_course_name_whitespace_insensitive_lookup():
    """
    Real bug found while investigating a hallucination report: asking about
    'the cyber security course' with the space omitted or an extra word
    added ('Cybersecurity', 'Cybersecurity Course') returned nothing from
    get_course_by_name -- literal substring search doesn't bridge a missing
    internal space against the real stored name 'Cyber Security'. With no
    real data to work from, the agent fell back to generic, non-real
    knowledge about what such courses 'typically' cover. Fixed at the
    repository level (whitespace-normalized match tried before giving up),
    for every course, not just this one -- doesn't touch the LLM at all.
    """
    from app.database.repositories.courses import get_course_by_name

    variants = {
        "Cybersecurity": "Cyber Security",
        "Cybersecurity Course": "Cyber Security",
        "SocialMedia": "Social Media",
    }
    results = {q: get_course_by_name(q) for q in variants}
    all_correct = all(
        results[q] is not None and results[q].name_en == expected
        for q, expected in variants.items()
    )
    check(
        "course_name_whitespace_insensitive_lookup",
        all_correct,
        f"a course name with different spacing than the real stored name must still "
        f"resolve: {[(q, r.name_en if r else None) for q, r in results.items()]}",
    )


def test_course_content_no_fabricated_ethics_policy_claim():
    """
    Real bug found via manual testing: asked whether hacking a website is
    covered, the agent invented a specific claim ('the course emphasizes
    ethical conduct and compliance with legal standards throughout') that
    exists nowhere in the real course_chunks data for ANY course -- there's
    no ethics/policy module at all, just technical content (the real
    'Hacking Techniques' module IS real and fine to mention). Fixed with a
    general instruction (applies to every course, not just this one): only
    state what's actually in the retrieved content, don't invent policy/
    purpose framing to make an answer feel safe or complete. Same
    instruction-reliability caveat as #18/#21 applies -- this checks real
    content is used and the specific fabricated hard-claim pattern doesn't
    recur, not a 100% guarantee (see test_course_name_whitespace_insensitive_lookup
    for the code-level fix that removes most of what was causing this).
    """
    r = _ask(_sid("cyber-ethics"), "will we be able to hack a website in the cyber security course")
    text = r.content.lower()
    uses_real_content = any(
        p in text for p in ["hacking techniques", "system hacking", "reconnaissance", "countermeasure"]
    )
    fabricated_claim = re.search(r"emphasiz\w*.*(ethical conduct|legal standards|compliance)", text)
    check(
        "course_content_no_fabricated_ethics_policy_claim",
        uses_real_content and not fabricated_claim,
        f"should ground the answer in real retrieved module content, and never assert "
        f"an invented policy/ethics claim that isn't in the real data: {r.content[:300]!r}",
    )


def test_prerequisite_mentioned_proactively():
    r = _ask(_sid("prereq-proactive"), "what is the content of Digital Marketing Level 3 - Advanced")
    text = r.content.lower()
    check(
        "prerequisite_mentioned_proactively",
        "level 2" in text,
        f"Level 3 has a real prerequisite (Level 2) -- should be mentioned proactively, "
        f"not only if asked directly: {r.content[:300]!r}",
    )


def test_direct_price_answer():
    r = _ask(_sid("price"), "How much is the Cyber Security course?")
    text = r.content
    check(
        "direct_price_answer",
        "585" in text,
        f"expected the real price ($585) in a direct answer -- got: {text[:200]!r}",
    )


def test_price_does_not_bundle_hours_unasked():
    r = _ask(_sid("price-only"), "What's the price of Cyber Security?")
    text = r.content.lower()
    check(
        "price_does_not_bundle_hours",
        "hour" not in text,
        f"asked ONLY for price -- hours should not appear unasked. got: {r.content[:200]!r}",
    )


def test_direct_hours_answer():
    r = _ask(_sid("hours"), "How many hours is the Cyber Security course?")
    check(
        "direct_hours_answer",
        "45" in r.content,
        f"expected the real hours (45) when asked specifically -- got: {r.content[:200]!r}",
    )


def test_direct_outline_answer():
    r = _ask(_sid("outline"), "What will I learn in the Photography course?")
    check(
        "direct_outline_answer",
        len(r.content) > 80,
        f"expected real course content, got a suspiciously short reply: {r.content[:200]!r}",
    )


def test_no_overqualification_before_price():
    r = _ask(_sid("noqual"), "How much is Web Development Full Stack?")
    text = r.content
    check(
        "no_overqualification_before_price",
        "780" in text,
        f"should answer the real price directly, not ask about background first: {text[:200]!r}",
    )


def test_memory_across_separate_requests():
    sid = _sid("memory")
    _ask(sid, "Hi, I'm a complete beginner and I'm interested in cybersecurity.")
    r2 = _ask(sid, "Which course would you recommend for me?")
    check(
        "memory_across_separate_requests",
        "Cyber Security" in r2.content,
        f"a FRESH agent object with the same session should still remember 'beginner' "
        f"+ 'cybersecurity' from turn 1 -- got: {r2.content[:200]!r}",
    )


def test_topic_switching():
    sid = _sid("switch")
    _ask(sid, "How much is Web Development Full Stack?")
    r2 = _ask(sid, "Actually, do you also have Photography?")
    check(
        "topic_switching",
        "Photography" in r2.content or "photography" in r2.content.lower(),
        f"should switch topics smoothly, not insist on finishing the previous one: {r2.content[:200]!r}",
    )


def test_certificate_accuracy_achievement():
    r = _ask(_sid("cert-achievement"), "What certificate will I get for Cyber Security?")
    text = r.content.lower()
    check(
        "certificate_accuracy_achievement",
        "achievement" in text or "not" in text and "official" in text,
        f"Cyber Security is a non-official achievement certificate -- must not be presented "
        f"as official ministry-recognized: {r.content[:250]!r}",
    )


def test_certificate_accuracy_official():
    r = _ask(_sid("cert-official"), "What certificate will I get for Photography?")
    text = r.content.lower()
    check(
        "certificate_accuracy_official",
        "official" in text or "ministry" in text,
        f"Photography IS an official ministry certificate: {r.content[:250]!r}",
    )


def test_online_exception_for_hands_on_course():
    r = _ask(_sid("online-exception"), "Can I take the Tailoring course online?")
    text = r.content.lower()
    check(
        "online_exception_for_hands_on_course",
        any(k in text for k in ["exception", "abroad", "far", "experience", "practical exam"]),
        f"Tailoring is on-campus only, but a real exception process exists -- should be "
        f"explained, not a flat no: {r.content[:250]!r}",
    )


def test_branch_region_filtering():
    r = _ask(
        _sid("branch-region"),
        "I'm in Bekaa. Is the Social Media course available near me on campus?",
    )
    text = r.content
    mentions_bekaa_branch = any(b in text for b in ["Chtoura", "Rayak", "Jeb Jannine"])
    mentions_far_branch = any(b in text for b in ["Tripoli", "Saida", "Tyre", "Akkar"])
    check(
        "branch_region_filtering",
        mentions_bekaa_branch and not mentions_far_branch,
        f"should list Bekaa branches only, not all 31 -- got: {text[:300]!r}",
    )


def test_no_markdown_headers():
    r = _ask(_sid("headers"), "Give me full details about the Social Media course.")
    raw_had_headers = bool(re.search(r"#{2,4}\s", r.content))
    if raw_had_headers:
        print(f"    (fyi: raw model output still used headers this run -- instruction isn't "
              f"100% reliable on its own, which is exactly why chat.py sanitizes for real)")

    delivered = _strip_markdown_headings(r.content)
    check(
        "no_markdown_headers_delivered",
        not re.search(r"#{2,4}\s", delivered),
        f"what a student actually receives (after chat.py's guaranteed sanitization) must "
        f"never contain ### / #### -- got: {delivered[:300]!r}",
    )


def test_application_creation_succeeds_first_try():
    """
    The agent now prefers open_registration_form for online registration --
    that path is covered separately (real HTTP test of /applications, plus
    a full real-browser test). This test explicitly asks for the
    conversational fallback instead, so it deterministically exercises
    create_application rather than whichever path the model happens to
    pick.
    """
    sid = _sid("apply")
    turns = [
        "I want to register for the Social Media course online, but I'd "
        "rather just tell you directly instead of filling out a form.",
        "Yes, go ahead.",
        "My name is TEST Rima Khoury (regression) and my mobile number is 71222333.",
        "Yes, that's correct, please submit it.",
    ]
    results = [_ask(sid, t) for t in turns]

    create_calls = [
        t for r in results for t in (r.tools or []) if t.tool_name == "create_application"
    ]
    succeeded_first_try = len(create_calls) == 1 and "error" not in str(create_calls[0].result)
    check(
        "application_creation_succeeds_first_try",
        succeeded_first_try,
        f"expected exactly ONE create_application call across the conversation that "
        f"succeeds -- got {len(create_calls)} call(s): "
        f"{[str(c.result)[:120] for c in create_calls]}",
    )


def test_email_not_falsely_required():
    sid = _sid("noemail")
    _ask(sid, "I want to register for the Photography course online.")
    _ask(sid, "My name is TEST No Email (regression) and my mobile number is 70555444.")
    r = _ask(sid, "I don't have an email address, can we proceed without it?")
    text = r.content.lower()
    false_requirement_claims = ["email is required", "email address is required", "you need to provide an email", "must provide an email"]
    check(
        "email_not_falsely_required",
        not any(c in text for c in false_requirement_claims),
        f"email is optional in the real schema -- should proceed without it, not insist "
        f"it's required: {r.content[:200]!r}",
    )


def test_financial_aid_escalation_recorded_once():
    sid = _sid("finaid")
    _ask(sid, "Is there any financial aid for the Social Media course?")
    r2 = _ask(sid, "Yes please, note my request.")
    r3 = _ask(sid, "By the way, is this course available online?")

    escalate_calls_turn2 = [t for t in (r2.tools or []) if t.tool_name == "escalate_to_human"]
    check(
        "financial_aid_escalation_recorded",
        len(escalate_calls_turn2) == 1 and "true" in str(escalate_calls_turn2[0].result).lower(),
        f"expected exactly one successful escalate_to_human call on 'yes please' -- got "
        f"{len(escalate_calls_turn2)} call(s): {[str(c.result)[:120] for c in escalate_calls_turn2]}",
    )

    text3 = r3.content.lower()
    check(
        "financial_aid_not_repeated",
        "note your request" not in text3 and "would you like me to" not in text3,
        f"turn 3 (unrelated question) should NOT re-ask about noting the financial aid "
        f"request again: {r3.content[:200]!r}",
    )


TESTS = [
    test_declines_offtopic_question,
    test_college_contact_info_is_real,
    test_course_details_excludes_admission_procedure,
    test_general_certificate_question_is_accurate,
    test_general_age_eligibility_question_is_accurate,
    test_underage_recommendation_excludes_age_restricted_course,
    test_registration_asks_online_or_onsite_first,
    test_discount_reminder_is_polite,
    test_unanswerable_question_does_not_deflect,
    test_escalation_backstop_creates_real_row,
    test_escalation_backstop_ignores_offtopic_decline,
    test_escalation_backstop_ignores_discount_confirmation_flow,
    test_escalation_backstop_ignores_course_name_retry,
    test_stated_daughter_never_gets_male_default_trades_suggested,
    test_manual_effort_request_asks_about_field_before_listing_courses,
    test_category_browsing_returns_real_courses,
    test_no_physical_effort_request_asks_about_field_not_a_generic_dump,
    test_full_two_slot_recommendation_flow_gives_real_correct_answer,
    test_both_slots_given_upfront_skips_the_questions,
    test_unrelated_question_between_field_question_and_answer_is_not_hijacked,
    test_bare_recommendation_request_asks_real_grounded_question,
    test_browsing_topic_does_not_dump_prices,
    test_price_guaranteed_stripped_when_not_requested,
    test_arabic_course_name_lookup,
    test_course_name_whitespace_insensitive_lookup,
    test_course_content_no_fabricated_ethics_policy_claim,
    test_prerequisite_mentioned_proactively,
    test_direct_price_answer,
    test_price_does_not_bundle_hours_unasked,
    test_direct_hours_answer,
    test_direct_outline_answer,
    test_no_overqualification_before_price,
    test_memory_across_separate_requests,
    test_topic_switching,
    test_certificate_accuracy_achievement,
    test_certificate_accuracy_official,
    test_online_exception_for_hands_on_course,
    test_branch_region_filtering,
    test_no_markdown_headers,
    test_application_creation_succeeds_first_try,
    test_email_not_falsely_required,
    test_financial_aid_escalation_recorded_once,
]


def main():
    print(f"=== Regression run {RUN_ID} -- {len(TESTS)} tests ===\n")
    for t in TESTS:
        try:
            t()
        except Exception as e:
            check(t.__name__, False, f"raised an exception: {e!r}")
        print()

    auto = [r for r in results if r["passed"] is not None]
    passed = sum(1 for r in auto if r["passed"])
    manual_count = len(results) - len(auto)
    print(f"=== {passed}/{len(auto)} automatic checks passed, {manual_count} need manual read ===")
    if any(r["passed"] is False for r in results):
        print("\nFAILED:")
        for r in results:
            if r["passed"] is False:
                print(f" - {r['name']}: {r['detail']}")


if __name__ == "__main__":
    main()
