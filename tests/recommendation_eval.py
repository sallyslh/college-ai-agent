"""
A growing evaluation dataset for the course recommendation pipeline
(services/recommendation.py + services/course_reasoning.py) -- real
input -> expected real outcome, built from actual bugs found through
manual testing (see tests/test_log.md #33-#37).

This is different from tests/test_rag.py: that file tests the MECHANISM
(does the age filter work, does the category boost work, does the
reasoning step avoid hallucinating). This file is a plain, scannable
answer key of real scenarios -- add a case here any time a new real
example is found, so the next change to the recommendation logic can be
checked against everything ever discovered, not just judged by eye again.

Every expectation is a GENERAL property (e.g. "must never include a
specific wrong course", "the real trades must be present"), never an
exact-match snapshot of one run's exact wording -- this is a reasoning
system, not a lookup table, so exact phrasing can legitimately vary run
to run. What must NOT vary is whether it gets the real, important facts
right.

Usage (from backend/):
    python ../tests/recommendation_eval.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.services.recommendation import recommend_courses  # noqa: E402
from app.services.course_reasoning import reason_about_course_fit  # noqa: E402

results = []


def check(name: str, condition: bool, detail: str):
    results.append({"name": name, "passed": condition, "detail": detail})
    print(f"[{'PASS' if condition else 'FAIL'}] {name} -- {detail}")


# ---------------------------------------------------------------------------
# Cases for recommend_courses (goal + optional interests/age/delivery ->
# a ranked, real, explained result)
# ---------------------------------------------------------------------------

RECOMMEND_CASES = [
    {
        "name": "fashion_interest_beats_business_wording",
        "why": "Fashion has only 1 real course (Tailoring) -- used to lose to "
               "'Business/Project management' because the goal sentence also "
               "said 'start a business'. See #33.",
        "kwargs": dict(
            goal="University graduate interested in Fashion, hoping to start a business.",
            interests=["Fashion"],
        ),
        "top_should_be_one_of": ["Tailoring"],
        "must_not_appear_in_candidates": ["Business/Project management"],
    },
    {
        "name": "underage_student_excluded_from_18plus_courses",
        "why": "A stated 15-year-old was recommended 'Health Care' (real 18+ "
               "requirement only mentioned as a caveat afterward). See #35.",
        "kwargs": dict(
            goal="I am 15 years old and interested in health care and medicine as a career.",
            student_age=15,
        ),
        "must_not_appear_in_candidates": ["Health Care", "Pharmacy Assistant"],
        "must_not_be_top": ["Health Care", "Pharmacy Assistant"],
    },
    {
        "name": "eligible_adult_not_wrongly_blocked",
        "why": "The age constraint must only ever block someone genuinely too "
               "young -- confirms it doesn't over-trigger for someone who "
               "actually qualifies.",
        "kwargs": dict(
            goal="I am 20 years old and interested in health care and medicine as a career.",
            student_age=20,
            top_n=8,
        ),
        "must_appear_in_candidates": ["Health Care"],
    },
    {
        "name": "beauty_interest_still_correct_with_reasoning_pipeline",
        "why": "Beauty was already 25/25 reliable before the reasoning rewrite -- "
               "confirms the rewrite didn't regress an already-solid case.",
        "kwargs": dict(
            goal="University graduate interested in Beauty, hoping to start a business.",
            interests=["Beauty"],
        ),
        "top_category_should_be": "Beauty",
    },
]


# ---------------------------------------------------------------------------
# Cases for reason_about_course_fit (subjective, open-ended requests with
# no known category/age/delivery constraint)
# ---------------------------------------------------------------------------

REASONING_CASES = [
    {
        "name": "manual_effort_finds_real_trades_not_a_category_dump",
        "why": "Used to guess a category name (e.g. Health & Sports) and dump "
               "the whole thing, wrongly including knowledge-heavy courses "
               "like Nutrition/Pharmacy Assistant. See #36. Only requires "
               "Aluminum/Plumbing, not Motorcycle Repair -- that course has "
               "ZERO real outline content in the database at all (one of 23 "
               "such courses, a real data gap, not a code bug -- see "
               "test_log.md), so it's judged on name alone and can't be "
               "held to the same bar as courses with real content to reason "
               "from. top_n widened since the reasoning step legitimately "
               "started finding MORE real manual trades (Hairdressing, "
               "Makeup) after later improvements -- a genuine improvement, "
               "not a reason to fail this check.",
        "request": "I am interested in fields that need manual effort, not mindset.",
        "top_n": 8,
        "must_appear": ["Aluminum", "Plumbing"],
        "must_not_appear": [
            "Nutrition", "Pharmacy Assistant", "Introduction to programming", "PHP",
        ],
    },
    {
        "name": "creative_not_technical_finds_real_creative_courses",
        "why": "A differently-worded subjective request -- confirms the "
               "reasoning step generalizes, not just to the one phrasing "
               "that was reported as a bug.",
        "request": "something creative that does not involve much technical or computer work",
        "must_appear_any_of": [
            "Photography", "Cake Design", "Chocolate Design", "Oriental Sweets", "Occidental Sweets",
        ],
    },
    {
        "name": "unrelated_request_returns_honest_no_match",
        "why": "A genuine college advisor wouldn't force a weak match for "
               "something completely outside the catalog.",
        "request": "I want to become an astronaut and travel to Mars.",
        "expect_no_match": True,
    },
    {
        "name": "no_strong_educational_background_finds_real_practical_courses",
        "why": "Real bug: this exact phrase returned NO MATCH -- the reasoning "
               "step was reading 'doesn't like to study' too literally (as "
               "'requires zero learning', which no course satisfies) instead "
               "of as 'wants practical/hands-on over theory-heavy'. See #39.",
        "request": "a course for a young boy that have no strong educational "
                    "background and does not like to study",
        "top_n": 8,
        "must_appear_any_of": [
            "Barista", "Cake Design", "Chocolate Design", "Pastry",
            "Occidental Cooking", "Oriental Cooking", "Tailoring",
        ],
        "must_not_appear": ["Job readiness", "Business Development Skills"],
    },
]


def run_recommend_case(case: dict):
    result = recommend_courses(**case["kwargs"])
    candidate_names = {c["name"] for c in result["candidates"]}
    top = result["recommended_course"]

    ok = True
    notes = []

    if "top_should_be_one_of" in case:
        ok = ok and top in case["top_should_be_one_of"]
        notes.append(f"top={top!r} (expected one of {case['top_should_be_one_of']})")
    if "top_category_should_be" in case:
        top_candidate = next((c for c in result["candidates"] if c["name"] == top), None)
        top_cat = top_candidate["category"] if top_candidate else None
        ok = ok and top_cat == case["top_category_should_be"]
        notes.append(f"top_category={top_cat!r} (expected {case['top_category_should_be']!r})")
    if "must_not_appear_in_candidates" in case:
        bad = candidate_names & set(case["must_not_appear_in_candidates"])
        ok = ok and not bad
        notes.append(f"forbidden_present={bad or 'none'}")
    if "must_not_be_top" in case:
        ok = ok and top not in case["must_not_be_top"]
        notes.append(f"top={top!r} (must not be in {case['must_not_be_top']})")
    if "must_appear_in_candidates" in case:
        missing = set(case["must_appear_in_candidates"]) - candidate_names
        ok = ok and not missing
        notes.append(f"missing={missing or 'none'}")

    check(case["name"], ok, f"{case['why']} -- {'; '.join(notes)}")


def run_reasoning_case(case: dict):
    result = reason_about_course_fit(case["request"], top_n=case.get("top_n", 5))
    matched_names = {m["name"] for m in result["matches"]}

    ok = True
    notes = [f"matched={matched_names or 'none'}"]

    if case.get("expect_no_match"):
        ok = ok and matched_names == set()
    if "must_appear" in case:
        missing = set(case["must_appear"]) - matched_names
        ok = ok and not missing
        notes.append(f"missing_required={missing or 'none'}")
    if "must_not_appear" in case:
        bad = matched_names & set(case["must_not_appear"])
        ok = ok and not bad
        notes.append(f"forbidden_present={bad or 'none'}")
    if "must_appear_any_of" in case:
        overlap = matched_names & set(case["must_appear_any_of"])
        ok = ok and bool(overlap)
        notes.append(f"any_of_overlap={overlap or 'none'}")

    check(case["name"], ok, f"{case['why']} -- {'; '.join(notes)}")


def main():
    print(f"=== Recommendation evaluation dataset -- {len(RECOMMEND_CASES) + len(REASONING_CASES)} cases ===\n")
    for case in RECOMMEND_CASES:
        run_recommend_case(case)
    for case in REASONING_CASES:
        run_reasoning_case(case)

    passed = sum(1 for r in results if r["passed"] is True)
    failed = [r for r in results if r["passed"] is False]
    print(f"\n=== {passed}/{len(results)} passed ===")
    if failed:
        print("\nFAILED:")
        for r in failed:
            print(f" - {r['name']}: {r['detail']}")


if __name__ == "__main__":
    main()
