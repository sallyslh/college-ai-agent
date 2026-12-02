import type { RegistrationFormData } from "../types";

const KEY = "cis-college-pending-registration";

// Registration now requires login. A student clicking "Register" while
// logged out gets bounced to /login and back -- router state doesn't
// survive that round trip, so the course they picked is stashed here
// instead and picked back up by Register.tsx.
export function stashPendingRegistration(form: RegistrationFormData): void {
  sessionStorage.setItem(KEY, JSON.stringify(form));
}

export function readPendingRegistration(): RegistrationFormData | null {
  const raw = sessionStorage.getItem(KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as RegistrationFormData;
  } catch {
    return null;
  }
}

export function clearPendingRegistration(): void {
  sessionStorage.removeItem(KEY);
}
