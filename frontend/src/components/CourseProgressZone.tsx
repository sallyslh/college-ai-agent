import { useEffect, useRef, useState } from "react";
import { motion } from "framer-motion";
import { useAuth } from "../context/AuthContext";
import { getCourseProgress, getWhatsNext, toggleCourseProgress } from "../services/api";
import type { ModuleProgress, WhatsNextResponse } from "../types";
import CourseCard from "./CourseCard";

interface CourseProgressZoneProps {
  courseId: number;
  courseName: string;
}

// The "current course" zone: real modules (from the course's real
// outline), a self-tracked timeline, and a real "what's next" suggestion.
// Completion is self-reported by the student -- not staff-verified, since
// no such tracking exists anywhere else in this project (see
// student_module_progress). That's shown honestly as "self-tracked", not
// implied to be an official record.
export default function CourseProgressZone({ courseId, courseName }: CourseProgressZoneProps) {
  const { token } = useAuth();
  const [modules, setModules] = useState<ModuleProgress[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [whatsNext, setWhatsNext] = useState<WhatsNextResponse | null>(null);
  const [whatsNextLoading, setWhatsNextLoading] = useState(false);
  const [openSection, setOpenSection] = useState<string | null>(null);
  // Bumped on every courseId change and read back once a whats-next fetch
  // resolves -- lets a resolving fetch tell whether it's still the one the
  // student actually cares about. Real bug found via manual testing: the
  // /whats-next call can take 16+ seconds (backend/app/api/account.py's
  // whats_next() falls back to recommend_courses() whenever a course has
  // no real prerequisite-linked next course, which runs a full LLM
  // reasoning pass over the eligible catalog -- see recommendation.py;
  // genuinely slow, not a bug in this component). Switching to a DIFFERENT
  // course before that slow fetch resolved meant the OLD course's
  // suggestions could land after the student had already moved on,
  // stamping another course's "what's next" onto the one they were
  // actually now looking at. whatsNextLoading exists so that wait is
  // visibly "working on it" instead of looking broken/stuck for 16
  // seconds; it does not make the answer arrive any faster.
  const requestIdRef = useRef(0);

  useEffect(() => {
    if (!token) return;
    setModules(null);
    setError(null);
    setWhatsNext(null);
    requestIdRef.current += 1;
    const thisRequestId = requestIdRef.current;

    getCourseProgress(courseId, token)
      .then(setModules)
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load your progress."));

    setWhatsNextLoading(true);
    getWhatsNext(courseId, token)
      .then((result) => {
        if (requestIdRef.current === thisRequestId) setWhatsNext(result);
      })
      .catch(() => {
        if (requestIdRef.current === thisRequestId) setWhatsNext(null);
      })
      .finally(() => {
        if (requestIdRef.current === thisRequestId) setWhatsNextLoading(false);
      });
  }, [courseId, token]);

  const completedCount = modules?.filter((m) => m.completed).length ?? 0;
  const percent = modules && modules.length > 0 ? Math.round((completedCount / modules.length) * 100) : 0;

  const handleToggle = async (section: string, completed: boolean) => {
    if (!token || !modules) return;
    const previous = modules;
    setModules(modules.map((m) => (m.section === section ? { ...m, completed } : m)));
    try {
      await toggleCourseProgress(courseId, section, completed, token);
    } catch {
      setModules(previous);
    }
  };

  if (error) return <p className="page-error">{error}</p>;
  if (!modules) return <p className="page-loading">Loading your course...</p>;

  const currentIndex = modules.findIndex((m) => !m.completed);

  return (
    <div className="progress-zone">
      <div className="progress-zone-head">
        <h3>{courseName}</h3>
        <span className="progress-zone-pct">{percent}% self-tracked</span>
      </div>

      {modules.length === 0 ? (
        <p className="page-subtitle">
          A detailed module outline isn't ingested for this course yet -- ask the AI Advisor what's
          covered.
        </p>
      ) : (
        <>
          <div className="progress-timeline">
            <div className="progress-timeline-track">
              <motion.div
                className="progress-timeline-fill"
                initial={false}
                animate={{ width: `${percent}%` }}
                transition={{ duration: 0.5, ease: [0.22, 1, 0.36, 1] }}
              />
            </div>
            <div className="progress-timeline-dots">
              {modules.map((m, i) => (
                <motion.span
                  key={m.section}
                  className={`progress-dot ${m.completed ? "done" : ""} ${i === currentIndex ? "current" : ""}`}
                  initial={{ scale: 0.5, opacity: 0 }}
                  animate={{ scale: 1, opacity: 1 }}
                  transition={{ delay: i * 0.05, type: "spring", stiffness: 320, damping: 18 }}
                  title={m.section}
                />
              ))}
            </div>
          </div>

          <div className="progress-modules">
            {modules.map((m, i) => (
              <div className="progress-module" key={m.section}>
                <label className="progress-module-check">
                  <input
                    type="checkbox"
                    checked={m.completed}
                    onChange={(e) => handleToggle(m.section, e.target.checked)}
                  />
                  <motion.span
                    className="progress-checkmark"
                    animate={m.completed ? { scale: [1, 1.3, 1] } : { scale: 1 }}
                    transition={{ duration: 0.35, ease: [0.34, 1.56, 0.64, 1] }}
                  >
                    {m.completed && (
                      <svg width="12" height="12" viewBox="0 0 24 24" fill="none">
                        <path
                          d="M4 12.5L9.5 18L20 6"
                          stroke="currentColor"
                          strokeWidth="3"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                        />
                      </svg>
                    )}
                  </motion.span>
                  <span className="progress-module-title">{m.section}</span>
                </label>
                <button
                  type="button"
                  className="progress-module-view"
                  onClick={() => setOpenSection(openSection === m.section ? null : m.section)}
                >
                  {openSection === m.section ? "Hide" : "View"}
                </button>
                {openSection === m.section && (
                  <p className="outline-body progress-module-body">{m.text}</p>
                )}
                {i === currentIndex && <span className="progress-module-flag">You're here</span>}
              </div>
            ))}
          </div>
        </>
      )}

      {whatsNextLoading && (
        <div className="whats-next whats-next-loading">
          <p className="page-loading">Finding what's next for you...</p>
        </div>
      )}

      {!whatsNextLoading && whatsNext && whatsNext.courses.length > 0 && (
        <div className="whats-next">
          <h4>{whatsNext.source === "prerequisite" ? "What's next in your training" : "You might also like"}</h4>
          <div className="course-grid">
            {whatsNext.courses.map((c) => (
              <CourseCard key={c.id} course={c} />
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
