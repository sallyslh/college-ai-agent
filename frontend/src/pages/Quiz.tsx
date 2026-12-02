import { useMemo, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { getRecommendations } from "../services/api";
import type { DeliveryMode, RecommendationResult } from "../types";
import RecommendationCard from "../components/RecommendationCard";
import { gridContainer, gridItem } from "../utils/motionVariants";

// Question set and option wording mirror data/recommendation_taxonomy.json's
// questionnaire_*_mapping tables (background, interest, work_style, goal,
// learning_preference, technical_preference) so the quiz asks the same
// questions the taxonomy was designed around. There's no deterministic
// scoring engine yet, so every answer here is folded into one free-text
// goal sentence sent to the existing real-reasoning /recommend endpoint --
// same pattern the quiz already used for background/interests/goal, just
// with two more dimensions added.

const BACKGROUND_OPTIONS: { id: string; label: string; phrase: string }[] = [
  { id: "student", label: "Student", phrase: "a student" },
  { id: "working_professional", label: "Working professional", phrase: "a working professional" },
  { id: "career_change", label: "Looking for a career change", phrase: "someone looking for a career change" },
  { id: "career_exploration", label: "Exploring my career options", phrase: "someone exploring their career options" },
  { id: "learn_something_new", label: "Want to learn something new", phrase: "someone who wants to learn something new" },
];

// Curated display buckets from recommendation_taxonomy.json's
// questionnaire_interest_display_mapping, with two changes: `design` and
// `visual_media` were dropped (both are exact subsets of `creative` in that
// same mapping) and `trades` was merged into `hands_on` (identical list in
// the source mapping) -- the taxonomy file itself flags that mapping as "a
// starting point," so this is a real cleanup, not an arbitrary edit.
// `categories` are the real DB category name(s) each bucket resolves to, so
// the existing `interests` filter param sent to /recommend keeps working
// unchanged -- no backend change needed.
const INTEREST_BUCKETS: { id: string; label: string; categories: string[]; phrase: string }[] = [
  { id: "technology", label: "Technology", categories: ["Computer/IT"], phrase: "technology" },
  { id: "creative", label: "Creative / Design", categories: ["Design", "Photography"], phrase: "creative and design work" },
  { id: "business", label: "Business & Admin", categories: ["Administrative"], phrase: "business and administrative work" },
  { id: "beauty_fashion", label: "Beauty & Fashion", categories: ["Beauty", "Fashion", "Jewelry"], phrase: "beauty and fashion" },
  { id: "food", label: "Food & Culinary", categories: ["Cooking"], phrase: "cooking and culinary work" },
  { id: "hands_on", label: "Hands-on Trades", categories: ["Car Electronics"], phrase: "hands-on trade work" },
  { id: "health", label: "Health & Fitness", categories: ["Health & Sports"], phrase: "health and fitness" },
  { id: "languages", label: "Languages", categories: ["Languages"], phrase: "languages" },
  { id: "working_with_people", label: "Working with People", categories: ["Administrative", "Others"], phrase: "working directly with people" },
  { id: "unsure", label: "Not sure yet", categories: [], phrase: "" },
];

const WORK_STYLE_OPTIONS: { id: string; label: string; phrase: string }[] = [
  { id: "problem_solving", label: "Solving problems", phrase: "solving problems" },
  { id: "creative", label: "Creative work", phrase: "creative work" },
  { id: "hands_on", label: "Hands-on work", phrase: "hands-on, practical work" },
  { id: "working_with_people", label: "Working with people", phrase: "working closely with people" },
  { id: "technology", label: "Working with technology", phrase: "working with technology" },
  { id: "organizing", label: "Organizing and planning", phrase: "organizing and planning" },
  { id: "helping_others", label: "Helping others", phrase: "helping others" },
  { id: "working_independently", label: "Working independently", phrase: "working independently" },
];

const GOAL_OPTIONS: { id: string; label: string; phrase: string }[] = [
  { id: "start_new_career", label: "Start a new career", phrase: "start a new career" },
  { id: "advance_current_career", label: "Advance my current career", phrase: "advance their current career" },
  { id: "start_business", label: "Start my own business", phrase: "start their own business" },
  { id: "learn_income_generating_skill", label: "Learn an income-generating skill", phrase: "learn a skill that can generate income" },
  { id: "get_certificate", label: "Get a recognized certificate", phrase: "gain a recognized certificate" },
  { id: "learn_practical_skill", label: "Learn a practical skill", phrase: "learn a practical, usable skill" },
  { id: "personal_interest", label: "Just for personal interest", phrase: "learn something new purely out of personal interest" },
  { id: "explore_career", label: "Explore a career option", phrase: "explore a new career option" },
];

const LEARNING_PREFERENCE_OPTIONS: { id: string; label: string; phrase: string }[] = [
  { id: "mostly_theory", label: "Mostly theory / classroom", phrase: "prefers mostly theory-based, classroom learning" },
  { id: "mix_of_theory_and_practice", label: "A mix of theory and practice", phrase: "prefers a mix of theory and hands-on practice" },
  { id: "mostly_practical", label: "Mostly hands-on practice", phrase: "prefers mostly hands-on, practical learning" },
];

const TECHNICAL_PREFERENCE_OPTIONS: { id: string; label: string; phrase: string }[] = [
  { id: "low", label: "Low -- keep it simple", phrase: "prefers a course that isn't heavily technical" },
  { id: "medium", label: "Medium", phrase: "is fine with a moderate amount of technical complexity" },
  { id: "high", label: "High -- I like a challenge", phrase: "wants a technically challenging course" },
  { id: "unsure", label: "Not sure", phrase: "" },
];

const FORMAT_OPTIONS: { id: "online" | "on_campus" | "either"; label: string }[] = [
  { id: "online", label: "Online" },
  { id: "on_campus", label: "On campus" },
  { id: "either", label: "Either is fine" },
];

const STEPS = [
  "background",
  "interests",
  "work_style",
  "goal",
  "learning_preference",
  "technical_preference",
  "format",
] as const;
type Step = (typeof STEPS)[number];

interface Answers {
  background: string | null;
  interests: string[];
  workStyle: string[];
  goal: string | null;
  learningPreference: string | null;
  technicalPreference: string | null;
  format: "online" | "on_campus" | "either" | null;
}

const EMPTY_ANSWERS: Answers = {
  background: null,
  interests: [],
  workStyle: [],
  goal: null,
  learningPreference: null,
  technicalPreference: null,
  format: null,
};

const stepVariants = {
  enter: (dir: number) => ({ opacity: 0, x: dir > 0 ? 56 : -56 }),
  center: { opacity: 1, x: 0 },
  exit: (dir: number) => ({ opacity: 0, x: dir > 0 ? -56 : 56 }),
};

function buildGoalSentence(answers: Answers): string {
  const backgroundOption = BACKGROUND_OPTIONS.find((b) => b.id === answers.background);
  let sentence = backgroundOption ? backgroundOption.phrase : "a prospective student";
  sentence = sentence.charAt(0).toUpperCase() + sentence.slice(1);

  const interestPhrases = answers.interests
    .map((id) => INTEREST_BUCKETS.find((b) => b.id === id)?.phrase)
    .filter((p): p is string => !!p);
  if (interestPhrases.length > 0) {
    sentence += ` interested in ${interestPhrases.join(", ")}`;
  }

  const goalOption = GOAL_OPTIONS.find((g) => g.id === answers.goal);
  if (goalOption) {
    sentence += `, hoping to ${goalOption.phrase}`;
  }
  sentence += ".";

  const workStylePhrases = answers.workStyle
    .map((id) => WORK_STYLE_OPTIONS.find((w) => w.id === id)?.phrase)
    .filter((p): p is string => !!p);
  if (workStylePhrases.length > 0) {
    sentence += ` They enjoy ${workStylePhrases.join(", ")}.`;
  }

  const learningOption = LEARNING_PREFERENCE_OPTIONS.find((l) => l.id === answers.learningPreference);
  const technicalOption = TECHNICAL_PREFERENCE_OPTIONS.find((t) => t.id === answers.technicalPreference);
  const extraPhrases = [learningOption?.phrase, technicalOption?.phrase].filter((p): p is string => !!p);
  if (extraPhrases.length > 0) {
    const capitalized = extraPhrases[0].charAt(0).toUpperCase() + extraPhrases[0].slice(1);
    sentence += ` ${[capitalized, ...extraPhrases.slice(1)].join(" and ")}.`;
  }

  return sentence;
}

function resolveInterestCategories(interestIds: string[]): string[] {
  const categories = new Set<string>();
  interestIds.forEach((id) => {
    const bucket = INTEREST_BUCKETS.find((b) => b.id === id);
    bucket?.categories.forEach((c) => categories.add(c));
  });
  return Array.from(categories);
}

export default function Quiz() {
  const [stepIndex, setStepIndex] = useState(0);
  const [direction, setDirection] = useState(1);
  const [answers, setAnswers] = useState<Answers>(EMPTY_ANSWERS);
  const [result, setResult] = useState<RecommendationResult | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const step: Step | undefined = STEPS[stepIndex];

  const canAdvance = useMemo(() => {
    if (step === "background") return !!answers.background;
    if (step === "interests") return answers.interests.length > 0;
    if (step === "work_style") return answers.workStyle.length > 0;
    if (step === "goal") return !!answers.goal;
    if (step === "learning_preference") return !!answers.learningPreference;
    if (step === "technical_preference") return !!answers.technicalPreference;
    if (step === "format") return !!answers.format;
    return false;
  }, [step, answers]);

  const goToStep = (nextIndex: number) => {
    setDirection(nextIndex > stepIndex ? 1 : -1);
    setStepIndex(nextIndex);
  };

  const toggleInterest = (id: string) => {
    setAnswers((a) => ({
      ...a,
      interests: a.interests.includes(id) ? a.interests.filter((c) => c !== id) : [...a.interests, id],
    }));
  };

  const toggleWorkStyle = (id: string) => {
    setAnswers((a) => ({
      ...a,
      workStyle: a.workStyle.includes(id) ? a.workStyle.filter((w) => w !== id) : [...a.workStyle, id],
    }));
  };

  const selectedInterestCategories = useMemo(
    () => resolveInterestCategories(answers.interests),
    [answers.interests],
  );

  const finish = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const preferredDeliveryMode: DeliveryMode | undefined =
        answers.format && answers.format !== "either" ? answers.format : undefined;
      const goal = buildGoalSentence(answers);
      const recommendation = await getRecommendations(
        goal,
        preferredDeliveryMode,
        selectedInterestCategories.length > 0 ? selectedInterestCategories : undefined,
      );
      setResult(recommendation);
      setDirection(1);
      setStepIndex(STEPS.length);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong getting your matches.");
    } finally {
      setIsLoading(false);
    }
  };

  const restart = () => {
    setAnswers(EMPTY_ANSWERS);
    setResult(null);
    setError(null);
    setDirection(-1);
    setStepIndex(0);
  };

  return (
    <div className="page-section">
      <div className="page-section-inner quiz-inner">
        <div className="page-section-head">
          <div className="page-section-eyebrow">Find your course</div>
          <h1 className="page-title">Tell us a little about yourself.</h1>
          <p className="page-subtitle">
            A few quick questions, matched against our real course catalog by meaning -- not a
            hardcoded quiz key.
          </p>
        </div>

        {!result && (
          <>
            <div className="quiz-stamps">
              {STEPS.map((s, i) => (
                <div key={s} className={`quiz-stamp ${i < stepIndex ? "done" : i === stepIndex ? "active" : ""}`}>
                  {i + 1}
                </div>
              ))}
            </div>

            <div className="quiz-step-viewport">
              <AnimatePresence mode="wait" custom={direction} initial={false}>
                <motion.div
                  key={step}
                  className="quiz-question"
                  custom={direction}
                  variants={stepVariants}
                  initial="enter"
                  animate="center"
                  exit="exit"
                  transition={{ duration: 0.28, ease: [0.22, 1, 0.36, 1] }}
                >
                  {step === "background" && (
                    <>
                      <h2>What's your background?</h2>
                      <div className="quiz-options">
                        {BACKGROUND_OPTIONS.map((opt) => (
                          <button
                            key={opt.id}
                            type="button"
                            className={`quiz-option ${answers.background === opt.id ? "selected" : ""}`}
                            onClick={() => setAnswers((a) => ({ ...a, background: opt.id }))}
                          >
                            {opt.label}
                          </button>
                        ))}
                      </div>
                    </>
                  )}

                  {step === "interests" && (
                    <>
                      <h2>What do you enjoy?</h2>
                      <div className="quiz-options">
                        {INTEREST_BUCKETS.map((bucket) => (
                          <button
                            key={bucket.id}
                            type="button"
                            className={`quiz-option ${answers.interests.includes(bucket.id) ? "selected" : ""}`}
                            onClick={() => toggleInterest(bucket.id)}
                          >
                            {bucket.label}
                          </button>
                        ))}
                      </div>
                    </>
                  )}

                  {step === "work_style" && (
                    <>
                      <h2>What kind of work do you enjoy?</h2>
                      <div className="quiz-options">
                        {WORK_STYLE_OPTIONS.map((opt) => (
                          <button
                            key={opt.id}
                            type="button"
                            className={`quiz-option ${answers.workStyle.includes(opt.id) ? "selected" : ""}`}
                            onClick={() => toggleWorkStyle(opt.id)}
                          >
                            {opt.label}
                          </button>
                        ))}
                      </div>
                    </>
                  )}

                  {step === "goal" && (
                    <>
                      <h2>What are you hoping to achieve?</h2>
                      <div className="quiz-options">
                        {GOAL_OPTIONS.map((opt) => (
                          <button
                            key={opt.id}
                            type="button"
                            className={`quiz-option ${answers.goal === opt.id ? "selected" : ""}`}
                            onClick={() => setAnswers((a) => ({ ...a, goal: opt.id }))}
                          >
                            {opt.label}
                          </button>
                        ))}
                      </div>
                    </>
                  )}

                  {step === "learning_preference" && (
                    <>
                      <h2>How do you prefer to learn?</h2>
                      <div className="quiz-options">
                        {LEARNING_PREFERENCE_OPTIONS.map((opt) => (
                          <button
                            key={opt.id}
                            type="button"
                            className={`quiz-option ${answers.learningPreference === opt.id ? "selected" : ""}`}
                            onClick={() => setAnswers((a) => ({ ...a, learningPreference: opt.id }))}
                          >
                            {opt.label}
                          </button>
                        ))}
                      </div>
                    </>
                  )}

                  {step === "technical_preference" && (
                    <>
                      <h2>How technical do you want the course to be?</h2>
                      <div className="quiz-options">
                        {TECHNICAL_PREFERENCE_OPTIONS.map((opt) => (
                          <button
                            key={opt.id}
                            type="button"
                            className={`quiz-option ${answers.technicalPreference === opt.id ? "selected" : ""}`}
                            onClick={() => setAnswers((a) => ({ ...a, technicalPreference: opt.id }))}
                          >
                            {opt.label}
                          </button>
                        ))}
                      </div>
                    </>
                  )}

                  {step === "format" && (
                    <>
                      <h2>How would you prefer to learn?</h2>
                      <div className="quiz-options">
                        {FORMAT_OPTIONS.map((opt) => (
                          <button
                            key={opt.id}
                            type="button"
                            className={`quiz-option ${answers.format === opt.id ? "selected" : ""}`}
                            onClick={() => setAnswers((a) => ({ ...a, format: opt.id }))}
                          >
                            {opt.label}
                          </button>
                        ))}
                      </div>
                    </>
                  )}
                </motion.div>
              </AnimatePresence>
            </div>

            {error && <p className="page-error">{error}</p>}

            <div className="quiz-nav">
              <button
                type="button"
                className="quiz-navbtn"
                disabled={stepIndex === 0}
                onClick={() => goToStep(stepIndex - 1)}
              >
                Back
              </button>
              {stepIndex < STEPS.length - 1 ? (
                <button
                  type="button"
                  className="quiz-navbtn primary"
                  disabled={!canAdvance}
                  onClick={() => goToStep(stepIndex + 1)}
                >
                  Next
                </button>
              ) : (
                <button type="button" className="quiz-navbtn primary" disabled={!canAdvance || isLoading} onClick={finish}>
                  {isLoading ? "Finding matches..." : "See my matches"}
                </button>
              )}
            </div>
          </>
        )}

        {result && (
          <div className="quiz-results">
            {result.candidates.length === 0 ? (
              <div className="quiz-empty">
                <p>No course in our catalog matched closely enough.</p>
                {result.required_followup.map((note) => (
                  <p key={note} className="page-subtitle">
                    {note}
                  </p>
                ))}
              </div>
            ) : (
              <>
                <p className="page-subtitle">Courses we think could be a great fit</p>
                <motion.div className="course-grid" variants={gridContainer} initial="hidden" animate="show">
                  {result.candidates.map((candidate) => (
                    <motion.div key={candidate.id} variants={gridItem}>
                      <RecommendationCard
                        candidate={candidate}
                        isTopMatch={candidate.name === result.recommended_course}
                        selectedInterests={selectedInterestCategories}
                      />
                    </motion.div>
                  ))}
                </motion.div>
              </>
            )}
            <div className="page-section-footer">
              <button type="button" className="btn-ghost" onClick={restart}>
                Retake the quiz
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
