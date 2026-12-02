import type { CourseSummary } from "../types";
import { formatCertificate, formatDeliveryMode } from "./CourseCard";

interface CompareTableProps {
  courses: CourseSummary[];
  onClose: () => void;
}

const ROWS: [string, (c: CourseSummary) => string][] = [
  ["Category", (c) => c.category],
  ["Hours", (c) => `${c.hours}h`],
  ["Price", (c) => `$${c.price_usd}`],
  ["Format", (c) => formatDeliveryMode(c.delivery_mode)],
  ["Certificate", (c) => formatCertificate(c.certificate_type)],
];

export default function CompareTable({ courses, onClose }: CompareTableProps) {
  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-panel modal-panel-wide" onClick={(e) => e.stopPropagation()}>
        <button type="button" className="modal-close" onClick={onClose} aria-label="Close">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden="true">
            <path d="M5 5L19 19M5 19L19 5" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
          </svg>
        </button>
        <div className="compare-table-wrap">
          <table className="compare-table">
            <thead>
              <tr>
                <th scope="col" />
                {courses.map((c) => (
                  <th key={c.id} scope="col">
                    {c.name}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {ROWS.map(([label, getValue]) => (
                <tr key={label}>
                  <th scope="row">{label}</th>
                  {courses.map((c) => (
                    <td key={c.id}>{getValue(c)}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
