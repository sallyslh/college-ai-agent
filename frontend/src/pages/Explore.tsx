import { useEffect, useMemo, useState } from "react";
import { motion } from "framer-motion";
import { getCourses } from "../services/api";
import type { CourseSummary } from "../types";
import CourseCard from "../components/CourseCard";
import CompareBar from "../components/CompareBar";
import CompareTable from "../components/CompareTable";
import { gridContainer, gridItem } from "../utils/motionVariants";

const MAX_COMPARE = 3;

export default function Explore() {
  const [courses, setCourses] = useState<CourseSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [activeCategory, setActiveCategory] = useState("All");
  const [compareMode, setCompareMode] = useState(false);
  const [compareSet, setCompareSet] = useState<CourseSummary[]>([]);
  const [showCompareTable, setShowCompareTable] = useState(false);

  useEffect(() => {
    getCourses()
      .then(setCourses)
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load courses."));
  }, []);

  // Real category names as they exist in the database -- never a
  // hardcoded guess at what categories might exist.
  const categories = useMemo(() => {
    if (!courses) return ["All"];
    return ["All", ...Array.from(new Set(courses.map((c) => c.category))).sort()];
  }, [courses]);

  const filteredCourses = useMemo(() => {
    if (!courses) return [];
    return activeCategory === "All" ? courses : courses.filter((c) => c.category === activeCategory);
  }, [courses, activeCategory]);

  const toggleCompare = (course: CourseSummary) => {
    setCompareSet((set) => {
      if (set.find((c) => c.id === course.id)) return set.filter((c) => c.id !== course.id);
      if (set.length >= MAX_COMPARE) return set;
      return [...set, course];
    });
  };

  const exitCompareMode = () => {
    setCompareMode(false);
    setCompareSet([]);
  };

  return (
    <div className="page-section">
      <div className="page-section-inner">
        <div className="page-section-head">
          <div className="page-section-eyebrow">Explore courses</div>
          <h1 className="page-title">Browse the full catalog.</h1>
          <p className="page-subtitle">Every course here is real -- pulled straight from the college's catalog.</p>
        </div>

        {error && <p className="page-error">{error}</p>}

        {!error && !courses && <p className="page-loading">Loading courses...</p>}

        {courses && (
          <>
            <div className="filter-row">
              {categories.map((category) => (
                <button
                  key={category}
                  type="button"
                  className={`filter-chip ${activeCategory === category ? "active" : ""}`}
                  onClick={() => setActiveCategory(category)}
                >
                  {category}
                </button>
              ))}
            </div>

            <motion.div
              className="course-grid"
              key={activeCategory}
              variants={gridContainer}
              initial="hidden"
              animate="show"
            >
              {filteredCourses.map((course) => (
                <motion.div key={course.id} variants={gridItem}>
                  <CourseCard
                    course={course}
                    compareMode={compareMode}
                    selected={!!compareSet.find((c) => c.id === course.id)}
                    onToggleCompare={toggleCompare}
                  />
                </motion.div>
              ))}
            </motion.div>

            <div className="page-section-footer">
              <button
                type="button"
                className="btn-ghost"
                onClick={() => (compareMode ? exitCompareMode() : setCompareMode(true))}
              >
                {compareMode ? "Cancel compare" : "Compare courses"}
              </button>
            </div>
          </>
        )}
      </div>

      {compareMode && compareSet.length > 0 && (
        <CompareBar
          count={compareSet.length}
          onCancel={exitCompareMode}
          onCompare={() => setShowCompareTable(true)}
        />
      )}

      {showCompareTable && (
        <CompareTable courses={compareSet} onClose={() => setShowCompareTable(false)} />
      )}
    </div>
  );
}
