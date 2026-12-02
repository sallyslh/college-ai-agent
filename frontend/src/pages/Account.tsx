import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { getMyApplications } from "../services/api";
import type { ApplicationSummary } from "../types";
import CourseProgressZone from "../components/CourseProgressZone";

export default function Account() {
  const { student, token, logout } = useAuth();
  const [applications, setApplications] = useState<ApplicationSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [selectedCourseId, setSelectedCourseId] = useState<number | null>(null);

  useEffect(() => {
    if (!token) return;
    getMyApplications(token)
      .then((apps) => {
        setApplications(apps);
        const withCourse = apps.find((a) => a.course_id !== null);
        if (withCourse) setSelectedCourseId(withCourse.course_id);
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load your applications."));
  }, [token]);

  const selectedApplication = applications?.find((a) => a.course_id === selectedCourseId);
  const firstName = student?.full_name.split(" ")[0] ?? "there";

  return (
    <div className="page-section">
      <div className="page-section-inner">
        <div className="page-section-head">
          <div className="page-section-eyebrow">My account</div>
          <h1 className="page-title">Hi, {firstName}.</h1>
          <p className="page-subtitle">Your real applications and course progress, in one place.</p>
        </div>

        {error && <p className="page-error">{error}</p>}
        {!error && !applications && <p className="page-loading">Loading your account...</p>}

        {applications && applications.length === 0 && (
          <div className="quiz-empty">
            <p>You haven't registered for a course yet.</p>
            <div className="home-links">
              <Link to="/explore" className="btn-ghost">
                Explore courses
              </Link>
              <Link to="/quiz" className="btn-ghost">
                Take the quiz
              </Link>
            </div>
          </div>
        )}

        {applications && applications.length > 0 && (
          <>
            {applications.length > 1 && (
              <div className="application-chips">
                {applications.map((app) => (
                  <button
                    key={app.application_id}
                    type="button"
                    className={`application-chip ${selectedCourseId === app.course_id ? "active" : ""}`}
                    onClick={() => app.course_id !== null && setSelectedCourseId(app.course_id)}
                    disabled={app.course_id === null}
                  >
                    <span className="application-chip-course">{app.course ?? "Unknown course"}</span>
                    <span className={`application-chip-status status-${app.status}`}>{app.status}</span>
                  </button>
                ))}
              </div>
            )}

            {selectedApplication?.course_id != null && (
              <CourseProgressZone
                courseId={selectedApplication.course_id}
                courseName={selectedApplication.course ?? "Your course"}
              />
            )}
          </>
        )}

        <div className="page-section-footer">
          <button type="button" className="btn-ghost" onClick={logout}>
            Log out
          </button>
        </div>
      </div>
    </div>
  );
}
