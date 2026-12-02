import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { getBranches, getCourseDetail } from "../services/api";
import type { CourseDetail as CourseDetailType, RegistrationFormData } from "../types";
import { formatCertificate, formatDeliveryMode } from "../components/CourseCard";
import { buildOutlineSections } from "../utils/courseOutline";
import { stashPendingRegistration } from "../utils/pendingRegistration";

export default function CourseDetail() {
  const { courseId } = useParams<{ courseId: string }>();
  const navigate = useNavigate();
  const [course, setCourse] = useState<CourseDetailType | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [openModuleIndex, setOpenModuleIndex] = useState<number | null>(null);
  const [branchCount, setBranchCount] = useState<number | null>(null);

  useEffect(() => {
    if (!courseId) return;
    setCourse(null);
    setError(null);
    getCourseDetail(Number(courseId))
      .then(setCourse)
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load this course."));
  }, [courseId]);

  useEffect(() => {
    if (!course || course.delivery_mode === "online") return;
    getBranches()
      .then((branches) => setBranchCount(branches.length))
      .catch(() => setBranchCount(null));
  }, [course]);

  if (error) {
    return (
      <div className="page-section">
        <div className="page-section-inner">
          <p className="page-error">{error}</p>
          <Link to="/explore" className="btn-ghost">
            Back to Explore
          </Link>
        </div>
      </div>
    );
  }

  if (!course) {
    return (
      <div className="page-section">
        <div className="page-section-inner">
          <p className="page-loading">Loading course...</p>
        </div>
      </div>
    );
  }

  const registrationForm: RegistrationFormData = {
    course_name: course.name,
    price_usd: course.price_usd,
    hours: course.hours,
    course_type: course.delivery_mode,
    branch_name: null,
  };

  return (
    <div className="page-section">
      <div className="page-section-inner">
        <Link to="/explore" className="detail-back">
          &larr; Back to Explore
        </Link>

        <div className="detail-category">{course.category}</div>
        <h1 className="page-title detail-title">{course.name}</h1>

        <div className="info-cards">
          <div className="info-card">
            <div className="info-card-val">{course.hours}h</div>
            <div className="info-card-lbl">Duration</div>
          </div>
          <div className="info-card">
            <div className="info-card-val">${course.price_usd}</div>
            <div className="info-card-lbl">Price</div>
          </div>
          <div className="info-card">
            <div className="info-card-val">{formatDeliveryMode(course.delivery_mode)}</div>
            <div className="info-card-lbl">Format</div>
          </div>
          <div className="info-card">
            <div className="info-card-val">{formatCertificate(course.certificate_type)}</div>
            <div className="info-card-lbl">Certificate</div>
          </div>
        </div>

        {course.certificate_explanation && <p className="detail-note">{course.certificate_explanation}</p>}

        {course.eligibility_notes && (
          <div className="detail-callout">
            <h3>Eligibility</h3>
            <p>{course.eligibility_notes}</p>
          </div>
        )}

        {course.delivery_mode !== "online" && branchCount !== null && (
          <p className="detail-note">
            Offered on-campus at {branchCount} CIS College branches across Lebanon. Ask the AI
            Advisor for the one nearest you.
          </p>
        )}

        <div className="detail-outline">
          <h3 className="detail-outline-heading">Course outline</h3>

          {course.outline ? (
            <>
              {course.outline.prerequisites.length > 0 && (
                <p className="detail-note">
                  Prerequisite: {course.outline.prerequisites.join(", ")}
                </p>
              )}
              {buildOutlineSections(course.outline.modules).map((section, i) => (
                <div className="outline-item" key={`${section.title}-${i}`}>
                  <button
                    type="button"
                    className="outline-head"
                    onClick={() => setOpenModuleIndex(openModuleIndex === i ? null : i)}
                    aria-expanded={openModuleIndex === i}
                  >
                    <span className="outline-head-title">{section.title || `Section ${i + 1}`}</span>
                    <span className={`outline-chevron ${openModuleIndex === i ? "open" : ""}`} aria-hidden="true">
                      <svg width="16" height="16" viewBox="0 0 24 24" fill="none">
                        <path d="M6 9l6 6 6-6" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
                      </svg>
                    </span>
                  </button>
                  {openModuleIndex === i && (
                    <div className="outline-body">
                      {section.paragraphs.map((p, pi) => (
                        <p key={pi}>{p}</p>
                      ))}
                      {section.bullets.length > 0 && (
                        <ul className="outline-list">
                          {section.bullets.map((b, bi) => (
                            <li key={bi}>{b}</li>
                          ))}
                        </ul>
                      )}
                    </div>
                  )}
                </div>
              ))}
            </>
          ) : (
            <p className="page-subtitle">
              A detailed module outline isn't ingested for this course yet -- ask the AI Advisor
              what it covers and it'll pull whatever's on record.
            </p>
          )}
        </div>

        <div className="detail-register">
          <button
            type="button"
            className="btn-primary"
            onClick={() => {
              stashPendingRegistration(registrationForm);
              navigate("/register", { state: registrationForm });
            }}
          >
            Register now
          </button>
        </div>
      </div>
    </div>
  );
}
