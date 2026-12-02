import { Link } from "react-router-dom";
import type { RecommendationCandidate } from "../types";
import { formatDeliveryMode } from "./CourseCard";
import { categoryColor } from "../utils/categoryColor";

interface RecommendationCardProps {
  candidate: RecommendationCandidate;
  isTopMatch: boolean;
  selectedInterests: string[];
}

// Purpose-built for recommend_courses()'s real response shape -- distinct
// from CourseCard, which is built for the catalog (/courses) shape. Shows
// WHY a course was picked (a real reason, a real fact about whether it's
// in the student's selected category) instead of a manufactured
// percentage -- a number like "54% match" implies more precision than a
// reasoning-based system actually has.
export default function RecommendationCard({ candidate, isTopMatch, selectedInterests }: RecommendationCardProps) {
  const { pastel, ink } = categoryColor(candidate.category ?? "");
  const outsideSelectedCategory = candidate.matched_interest === false;

  return (
    <Link to={`/courses/${candidate.id}`} className="course-card recommendation-card">
      <div className="course-card-thumb" style={{ background: pastel }}>
        <span className="course-card-initial" style={{ color: ink }}>
          {candidate.name.charAt(0)}
        </span>
        {isTopMatch && <span className="course-card-badge">Top match</span>}
      </div>
      <div className="course-card-body">
        {candidate.category && (
          <div className="course-card-category" style={{ color: ink }}>
            {candidate.category}
          </div>
        )}
        <h3 className="course-card-name">{candidate.name}</h3>
        <div className="course-card-meta">
          <span>{candidate.hours} hours</span>
          <span aria-hidden="true">&middot;</span>
          <span>{formatDeliveryMode(candidate.delivery_mode)}</span>
        </div>
        <div className="course-card-price">${candidate.price_usd}</div>

        <div className="recommendation-why">
          <div className="recommendation-why-label">Why this course?</div>
          {candidate.matched_interest === true && (
            <div className="recommendation-check recommendation-check-good">
              <span aria-hidden="true">&#10003;</span> Matches your interest in {candidate.category}
            </div>
          )}
          {outsideSelectedCategory && (
            <div className="recommendation-check recommendation-check-note">
              <span aria-hidden="true">&#9432;</span> Not in {selectedInterests.join("/")}, but included below
            </div>
          )}
          <p className="recommendation-reason-text">{candidate.reason}</p>
        </div>

        {candidate.potential_issues.length > 0 && (
          <p className="recommendation-caution">{candidate.potential_issues[0]}</p>
        )}
      </div>
    </Link>
  );
}
