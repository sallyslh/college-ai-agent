const SESSION_KEY = "cis-college-session-id";

export function getSessionId(): string {
  const existing = localStorage.getItem(SESSION_KEY);
  if (existing) return existing;
  const fresh = crypto.randomUUID();
  localStorage.setItem(SESSION_KEY, fresh);
  return fresh;
}

// Used by "New chat" -- generates and saves a fresh id so the next mount
// of Chat picks it up, starting a genuinely new conversation on the backend
// (a different Agno session, with no memory of the old one).
export function startNewSession(): string {
  const fresh = crypto.randomUUID();
  localStorage.setItem(SESSION_KEY, fresh);
  return fresh;
}
