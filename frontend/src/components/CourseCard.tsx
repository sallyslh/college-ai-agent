import { Link } from "react-router-dom";
import type { CourseSummary } from "../types";
import { categoryColor } from "../utils/categoryColor";

export function formatDeliveryMode(mode: string): string {
  if (mode === "online") return "Online";
  if (mode === "on_campus") return "On campus";
  return "On campus or online";
}

export function formatCertificate(type: string): string {
  return type === "official_ministry" ? "Ministry certificate" : "Achievement certificate";
}

interface CourseCardProps {
  course: CourseSummary;
  compareMode?: boolean;
  selected?: boolean;
  onToggleCompare?: (course: CourseSummary) => void;
}

export default function CourseCard({
  course,
  compareMode = false,
  selected = false,
  onToggleCompare,
}: CourseCardProps) {
  const { pastel, ink } = categoryColor(course.category);

  const body = (
    <>
      <div className="course-card-thumb" style={{ background: pastel }}>
        <span className="course-card-initial" style={{ color: ink }}>
          {course.name.charAt(0)}
        </span>
        {compareMode ? (
          <span className={`course-card-checkbox ${selected ? "checked" : ""}`} aria-hidden="true">
            {selected && (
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
          </span>
        ) : null}
      </div>
      <div className="course-card-body">
        <div className="course-card-category" style={{ color: ink }}>
          {course.category}
        </div>
        <h3 className="course-card-name">{course.name}</h3>
        <div className="course-card-meta">
          <span>{course.hours} hours</span>
          <span aria-hidden="true">&middot;</span>
          <span>{formatDeliveryMode(course.delivery_mode)}</span>
        </div>
        <div className="course-card-cert">{formatCertificate(course.certificate_type)}</div>
        <div className="course-card-price">${course.price_usd}</div>
      </div>
    </>
  );

  if (compareMode) {
    return (
      <button
        type="button"
        className={`course-card course-card-selectable ${selected ? "selected" : ""}`}
        onClick={() => onToggleCompare?.(course)}
        aria-pressed={selected}
      >
        {body}
      </button>
    );
  }

  return (
    <Link to={`/courses/${course.id}`} className="course-card">
      {body}
    </Link>
  );
}
