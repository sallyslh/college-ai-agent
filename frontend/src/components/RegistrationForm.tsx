import { useEffect, useState, type ChangeEvent, type FormEvent } from "react";
import { motion } from "framer-motion";
import type { CourseSummary, RegistrationFormData } from "../types";
import { getCourses, submitApplication, uploadIdDocument, type ApplicationResult } from "../services/api";
import { useAuth } from "../context/AuthContext";
import { clearPendingRegistration } from "../utils/pendingRegistration";

interface RegistrationFormProps {
  form: RegistrationFormData;
}

function formatDeliveryMode(courseType: string | null): string {
  if (courseType === "online") return "Online";
  if (courseType === "on_campus") return "On campus";
  if (courseType === "on_campus_online") return "On campus or online";
  return "Not specified";
}

// The actual registration form + submit logic (real fields matching the
// Application schema, same submitApplication/uploadIdDocument calls as
// always). Used by the /register page, whichever entry point sent the
// student there (course card, detail page, or the chat agent's
// open_registration_form) -- one submit path, not several copies.
export default function RegistrationForm({ form }: RegistrationFormProps) {
  const { student, token } = useAuth();
  const [courses, setCourses] = useState<CourseSummary[] | null>(null);
  const [coursesError, setCoursesError] = useState(false);
  const [selectedCourseName, setSelectedCourseName] = useState(form.course_name ?? "");
  const [fullName, setFullName] = useState(student?.full_name ?? "");
  const [mobile, setMobile] = useState("");
  const [email, setEmail] = useState(student?.email ?? "");
  const [branchName, setBranchName] = useState(form.branch_name ?? "");
  const [dateOfBirth, setDateOfBirth] = useState("");
  const [motherFullName, setMotherFullName] = useState("");
  const [nationality, setNationality] = useState("");
  const [placeOfBirth, setPlaceOfBirth] = useState("");
  const [birthRecordNumber, setBirthRecordNumber] = useState("");
  const [location, setLocation] = useState("");
  const [courseTiming, setCourseTiming] = useState<"" | "AM" | "PM">("");
  const [discountCode, setDiscountCode] = useState("");
  const [leadSource, setLeadSource] = useState("");
  const [leadSourceDetail, setLeadSourceDetail] = useState("");
  const [idDocument, setIdDocument] = useState<File | null>(null);
  const [idDocumentWarning, setIdDocumentWarning] = useState("");
  const [status, setStatus] = useState<"idle" | "submitting" | "success" | "error">("idle");
  const [errorMessage, setErrorMessage] = useState("");
  const [result, setResult] = useState<ApplicationResult | null>(null);

  // The real course catalog, for the in-form picker -- lets the student
  // confirm or change the course right here instead of the chat agent
  // needing to have already pinned down the exact one.
  useEffect(() => {
    getCourses()
      .then(setCourses)
      .catch(() => setCoursesError(true));
  }, []);

  const selectedCourse = courses?.find((c) => c.name === selectedCourseName) ?? null;

  const canSubmit =
    selectedCourseName.trim().length > 0 &&
    fullName.trim().length > 0 &&
    mobile.trim().length > 0 &&
    status !== "submitting";

  const handleIdDocumentChange = (e: ChangeEvent<HTMLInputElement>) => {
    setIdDocument(e.target.files?.[0] ?? null);
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!canSubmit) return;

    if (!token) {
      setErrorMessage("You've been logged out -- please log in again to register.");
      setStatus("error");
      return;
    }

    setStatus("submitting");
    setErrorMessage("");
    try {
      const submitted = await submitApplication(
        {
          student_full_name: fullName.trim(),
          mobile_number: mobile.trim(),
          course_name: selectedCourseName,
          email: email.trim() || undefined,
          branch_name: branchName.trim() || undefined,
          course_type: selectedCourse?.delivery_mode ?? form.course_type ?? undefined,
          date_of_birth: dateOfBirth || undefined,
          mother_full_name: motherFullName.trim() || undefined,
          nationality: nationality.trim() || undefined,
          place_of_birth: placeOfBirth.trim() || undefined,
          birth_record_number: birthRecordNumber.trim() || undefined,
          place_of_residence: location.trim() || undefined,
          course_timing: courseTiming || undefined,
          discount_code: discountCode.trim() || undefined,
          lead_source: leadSource || undefined,
          lead_source_detail: leadSourceDetail.trim() || undefined,
        },
        token,
      );

      // A photo issue should never undo an otherwise-successful application --
      // it just gets flagged so the student knows to bring it onsite instead.
      if (idDocument) {
        try {
          await uploadIdDocument(submitted.application_id, idDocument);
        } catch {
          setIdDocumentWarning(
            "Your application went through, but the ID/passport photo didn't upload -- please bring it with you instead.",
          );
        }
      }

      setResult(submitted);
      setStatus("success");
      clearPendingRegistration();
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : "Something went wrong.");
      setStatus("error");
    }
  };

  if (status === "success" && result) {
    return (
      <motion.div
        className="registration-card"
        initial={{ opacity: 0, scale: 0.92, y: 10 }}
        animate={{ opacity: 1, scale: 1, y: 0 }}
        transition={{ duration: 0.35, ease: [0.22, 1, 0.36, 1] }}
      >
        <div className="registration-success-title">
          <motion.span
            className="registration-success-badge"
            aria-hidden="true"
            initial={{ scale: 0, rotate: -30 }}
            animate={{ scale: 1, rotate: 0 }}
            transition={{ delay: 0.15, type: "spring", stiffness: 380, damping: 14 }}
          >
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none">
              <path d="M4 12.5L9.5 18L20 6" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </motion.span>
          Application submitted
        </div>
        <div className="registration-summary">
          <span>
            Application <strong>#{result.application_id}</strong>
          </span>
          <span>
            Course <strong>{result.course}</strong>
          </span>
          <span>
            Fee <strong>${result.course_fees}</strong>
          </span>
        </div>

        {idDocumentWarning && <p className="registration-error">{idDocumentWarning}</p>}

        <div className="payment-info">
          <h4>How to pay</h4>
          <ul>
            <li>Transfer via OMT</li>
            <li>Transfer via Money Wish</li>
            <li>Pay in person at any CIS College branch</li>
          </ul>
          <p className="payment-note">
            This confirms your application, not payment -- your seat is secured once payment is
            received. The admissions team will follow up with you directly about completing it.
          </p>
        </div>
      </motion.div>
    );
  }

  return (
    <form className="registration-card" onSubmit={handleSubmit}>
      <h3 className="registration-card-title">Register for a course</h3>

      {/* Grouped into the same sections as the real physical Admission
          Application form (Student Personal Info / Course Info / Source
          Of Lead) -- fieldset + legend is the semantically correct way to
          render "a labeled box of related fields", and doubles as the
          visual divider the paper form uses. Course comes first now: the
          picker lives right here instead of requiring the chat agent to
          have already confirmed one exact course before the form opens,
          and the real price/hours/mode summary appears right under it,
          once a course is actually selected. */}
      <fieldset className="pdf-section">
        <legend>Course</legend>

        <div className="form-field">
          <label htmlFor="reg-course">Course</label>
          <select
            id="reg-course"
            value={selectedCourseName}
            onChange={(e) => setSelectedCourseName(e.target.value)}
            required
            disabled={!courses}
          >
            <option value="" disabled>
              {courses ? "Select a course" : "Loading courses..."}
            </option>
            {courses?.map((c) => (
              <option key={c.id} value={c.name}>
                {c.name}
              </option>
            ))}
          </select>
          {coursesError && (
            <span className="form-field-hint">
              Couldn't load the course list -- please refresh and try again.
            </span>
          )}
        </div>

        {selectedCourse && (
          <div className="registration-summary">
            <span>
              Fee <strong>${selectedCourse.price_usd}</strong>
            </span>
            <span>
              Duration <strong>{selectedCourse.hours} hours</strong>
            </span>
            <span>
              Mode <strong>{formatDeliveryMode(selectedCourse.delivery_mode)}</strong>
            </span>
          </div>
        )}
      </fieldset>

      <fieldset className="pdf-section">
        <legend>Student Personal Info</legend>

        <div className="form-field">
          <label htmlFor="reg-name">Full name</label>
          <input
            id="reg-name"
            type="text"
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            required
          />
        </div>

        <div className="form-field">
          <label htmlFor="reg-mobile">Mobile number</label>
          <input
            id="reg-mobile"
            type="tel"
            value={mobile}
            onChange={(e) => setMobile(e.target.value)}
            required
          />
        </div>

        <div className="form-field">
          <label htmlFor="reg-email">Email (optional)</label>
          <input id="reg-email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} />
        </div>

        <div className="form-field">
          <label htmlFor="reg-dob">Date of birth (optional)</label>
          <input
            id="reg-dob"
            type="date"
            value={dateOfBirth}
            onChange={(e) => setDateOfBirth(e.target.value)}
          />
        </div>

        <div className="form-field">
          <label htmlFor="reg-mother-name">Mother's full name (optional)</label>
          <input
            id="reg-mother-name"
            type="text"
            value={motherFullName}
            onChange={(e) => setMotherFullName(e.target.value)}
          />
        </div>

        <div className="form-field">
          <label htmlFor="reg-nationality">Nationality (optional)</label>
          <input
            id="reg-nationality"
            type="text"
            value={nationality}
            onChange={(e) => setNationality(e.target.value)}
          />
        </div>

        <div className="form-field">
          <label htmlFor="reg-place-of-birth">Place of birth (optional)</label>
          <input
            id="reg-place-of-birth"
            type="text"
            value={placeOfBirth}
            onChange={(e) => setPlaceOfBirth(e.target.value)}
          />
        </div>

        <div className="form-field">
          <label htmlFor="reg-birth-record">Birth record number (optional)</label>
          <input
            id="reg-birth-record"
            type="text"
            value={birthRecordNumber}
            onChange={(e) => setBirthRecordNumber(e.target.value)}
          />
        </div>

        <div className="form-field">
          <label htmlFor="reg-location">Place of residence (optional)</label>
          <input
            id="reg-location"
            type="text"
            placeholder="Town / area of residence"
            value={location}
            onChange={(e) => setLocation(e.target.value)}
          />
        </div>
      </fieldset>

      <fieldset className="pdf-section">
        <legend>Course Info</legend>

        {selectedCourse?.delivery_mode !== "online" && (
          <div className="form-field">
            <label htmlFor="reg-branch">Preferred branch (optional)</label>
            <input
              id="reg-branch"
              type="text"
              value={branchName}
              onChange={(e) => setBranchName(e.target.value)}
            />
          </div>
        )}

        <div className="form-field">
          <span className="form-field-label">Course timing (optional)</span>
          <div className="form-field-radio-row">
            <label>
              <input
                type="radio"
                name="reg-course-timing"
                checked={courseTiming === "AM"}
                onChange={() => setCourseTiming("AM")}
              />
              AM
            </label>
            <label>
              <input
                type="radio"
                name="reg-course-timing"
                checked={courseTiming === "PM"}
                onChange={() => setCourseTiming("PM")}
              />
              PM
            </label>
          </div>
        </div>

        <div className="form-field">
          <label htmlFor="reg-discount-code">Discount code (optional)</label>
          <input
            id="reg-discount-code"
            type="text"
            placeholder="If you were given one"
            value={discountCode}
            onChange={(e) => setDiscountCode(e.target.value)}
          />
        </div>
      </fieldset>

      <fieldset className="pdf-section">
        <legend>Source Of Lead</legend>

        <div className="form-field">
          <label htmlFor="reg-lead-source">How did you hear about us? (optional)</label>
          <select
            id="reg-lead-source"
            value={leadSource}
            onChange={(e) => setLeadSource(e.target.value)}
          >
            <option value="">Prefer not to say</option>
            <option value="cis_lead">CIS College (ad, website, social media)</option>
            <option value="personal_lead">Came across it myself / personal decision</option>
            <option value="referral_lead">A friend or family member referred me</option>
          </select>
        </div>

        {leadSource === "referral_lead" && (
          <div className="form-field">
            <label htmlFor="reg-lead-detail">Who referred you? (optional)</label>
            <input
              id="reg-lead-detail"
              type="text"
              placeholder="Their name, if you'd like to tell us"
              value={leadSourceDetail}
              onChange={(e) => setLeadSourceDetail(e.target.value)}
            />
          </div>
        )}
      </fieldset>

      <fieldset className="pdf-section">
        <legend>Identification</legend>

        <div className="form-field">
          <label htmlFor="reg-id-document">ID or passport photo (optional)</label>
          <input
            id="reg-id-document"
            type="file"
            accept="image/jpeg,image/png,image/webp,application/pdf"
            onChange={handleIdDocumentChange}
          />
          <span className="form-field-hint">
            A Lebanese ID or passport copy is part of registration -- you can upload it now or bring
            it to your branch instead.
          </span>
        </div>
      </fieldset>

      <button type="submit" className="registration-submit" disabled={!canSubmit}>
        {status === "submitting" ? "Submitting..." : "Submit application"}
      </button>

      {status === "error" && <p className="registration-error">{errorMessage}</p>}
    </form>
  );
}
