import { useEffect, useState } from "react";
import { useLocation } from "react-router-dom";
import type { RegistrationFormData } from "../types";
import RegistrationForm from "../components/RegistrationForm";
import { readPendingRegistration, stashPendingRegistration } from "../utils/pendingRegistration";

// Real, blank shell -- used whenever nothing was handed off (someone
// landed on /register directly, e.g. from nav). The form itself now has
// a real course picker, so there's no dead-end state anymore the way
// there was when a course was required up front.
const BLANK_FORM: RegistrationFormData = {
  course_name: null,
  price_usd: null,
  hours: null,
  course_type: null,
  branch_name: null,
};

// Reached either from a course card/detail page's "Register Now", or from
// the chat when the agent calls open_registration_form -- both hand off
// whatever's already known (name, price, hours, format), which may be
// nothing at all now that the course picker lives in the form itself.
// Registration requires login (see RequireAuth in App.tsx), so the
// pending course also gets stashed in sessionStorage in case a login/
// signup detour loses the router state.
export default function Register() {
  const location = useLocation();
  const routerForm = location.state as RegistrationFormData | undefined;
  const [form] = useState<RegistrationFormData>(() => routerForm ?? readPendingRegistration() ?? BLANK_FORM);

  useEffect(() => {
    if (routerForm) stashPendingRegistration(routerForm);
  }, [routerForm]);

  return (
    <div className="page-section">
      <div className="page-section-inner register-inner">
        <div className="page-section-eyebrow">Register</div>
        <RegistrationForm form={form} />
      </div>
    </div>
  );
}
