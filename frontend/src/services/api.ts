// Calls the backend's /chat and /applications endpoints (see backend/app/api/).

import type {
  ApplicationSummary,
  AuthResponse,
  Branch,
  BranchMapPin,
  ConversationDetail,
  ConversationSummary,
  CourseDetail,
  CourseSummary,
  DeliveryMode,
  ModuleProgress,
  RecommendationResult,
  RegistrationFormData,
  Student,
  WhatsNextResponse,
} from "../types";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000";

export interface ChatResponse {
  session_id: string;
  response: string;
  registration_form?: RegistrationFormData | null;
  branch_map?: BranchMapPin[] | null;
  human_takeover: boolean;
  message_id: number | null;
}

export async function sendMessage(sessionId: string, message: string): Promise<ChatResponse> {
  const res = await fetch(`${API_BASE_URL}/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ session_id: sessionId, message }),
  });

  if (!res.ok) {
    throw new Error(`Chat request failed (${res.status})`);
  }

  return res.json();
}

// --- Voice input: student's recorded clip -> transcribed text ------------
// Separate from /chat -- the returned text is then sent through sendMessage
// above exactly like a typed message. See backend/app/api/voice.py.

export interface TranscribeResult {
  text: string;
  language: string;
}

export async function transcribeAudio(clip: Blob): Promise<TranscribeResult> {
  const formData = new FormData();
  formData.append("file", clip, "recording.webm");

  const res = await fetch(`${API_BASE_URL}/voice/transcribe`, {
    method: "POST",
    body: formData,
  });

  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail ?? `Transcription failed (${res.status})`);
  }

  return res.json();
}

export interface ApplicationSubmission {
  student_full_name: string;
  mobile_number: string;
  course_name: string;
  email?: string;
  branch_name?: string;
  course_type?: string;
  course_timing?: string;
  mother_full_name?: string;
  nationality?: string;
  place_of_birth?: string;
  birth_record_number?: string;
  place_of_residence?: string;
  date_of_birth?: string;
  discount_code?: string;
  lead_source?: string;
  lead_source_detail?: string;
}

export interface ApplicationResult {
  application_id: number;
  student_name: string;
  mobile_number: string;
  course: string;
  course_id: number | null;
  branch: string | null;
  course_fees: number;
  course_fees_after_discount: number | null;
  status: string;
}

function authHeaders(token: string): Record<string, string> {
  return { Authorization: `Bearer ${token}` };
}

// Goes straight to the backend -- not through the chat agent. That's the
// point: the form's data has a real, fixed shape, so there's nothing for
// an AI to interpret or get wrong. Requires login -- see AuthContext.
export async function submitApplication(
  data: ApplicationSubmission,
  token: string,
): Promise<ApplicationResult> {
  const res = await fetch(`${API_BASE_URL}/applications`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...authHeaders(token) },
    body: JSON.stringify(data),
  });

  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail ?? `Application request failed (${res.status})`);
  }

  return res.json();
}

// Uploaded as a second step, once the application (and its real id) exists.
// Kept separate from submitApplication so a photo issue never blocks the
// application itself from going through.
export async function uploadIdDocument(applicationId: number, file: File): Promise<void> {
  const formData = new FormData();
  formData.append("file", file);

  const res = await fetch(`${API_BASE_URL}/applications/${applicationId}/id-document`, {
    method: "POST",
    body: formData,
  });

  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail ?? `ID document upload failed (${res.status})`);
  }
}

// Catalog/browse endpoints -- read-only, never touch the chat agent. See
// backend/app/api/courses.py.

export async function getCourses(): Promise<CourseSummary[]> {
  const res = await fetch(`${API_BASE_URL}/courses`);
  if (!res.ok) throw new Error(`Failed to load courses (${res.status})`);
  return res.json();
}

export async function getCourseDetail(courseId: number): Promise<CourseDetail> {
  const res = await fetch(`${API_BASE_URL}/courses/${courseId}`);
  if (!res.ok) throw new Error(`Failed to load course (${res.status})`);
  return res.json();
}

export async function getBranches(): Promise<Branch[]> {
  const res = await fetch(`${API_BASE_URL}/branches`);
  if (!res.ok) throw new Error(`Failed to load branches (${res.status})`);
  return res.json();
}

// Calls the real recommend_courses() service (semantic search over real
// course_chunks) directly -- not through the chat agent, since the quiz
// has no conversation to maintain.
export async function getRecommendations(
  goal: string,
  preferredDeliveryMode?: DeliveryMode,
  interests?: string[],
): Promise<RecommendationResult> {
  const res = await fetch(`${API_BASE_URL}/recommend`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ goal, preferred_delivery_mode: preferredDeliveryMode, interests }),
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail ?? `Failed to get recommendations (${res.status})`);
  }
  return res.json();
}

// Auth + account endpoints -- see backend/app/api/auth.py and account.py.
// Real accounts (bcrypt-hashed passwords, opaque bearer tokens) -- no
// email verification or password reset yet, nothing in this project sends
// email.

async function parseErrorOr<T>(res: Response, fallback: string): Promise<T> {
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail ?? fallback);
  }
  return res.json();
}

export async function signup(fullName: string, email: string, password: string): Promise<AuthResponse> {
  const res = await fetch(`${API_BASE_URL}/auth/signup`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ full_name: fullName, email, password }),
  });
  return parseErrorOr(res, `Signup failed (${res.status})`);
}

export async function login(email: string, password: string): Promise<AuthResponse> {
  const res = await fetch(`${API_BASE_URL}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  return parseErrorOr(res, `Login failed (${res.status})`);
}

export async function logout(token: string): Promise<void> {
  await fetch(`${API_BASE_URL}/auth/logout`, { method: "POST", headers: authHeaders(token) });
}

export async function getMe(token: string): Promise<Student> {
  const res = await fetch(`${API_BASE_URL}/auth/me`, { headers: authHeaders(token) });
  return parseErrorOr(res, `Failed to load account (${res.status})`);
}

export async function getMyApplications(token: string): Promise<ApplicationSummary[]> {
  const res = await fetch(`${API_BASE_URL}/me/applications`, { headers: authHeaders(token) });
  return parseErrorOr(res, `Failed to load applications (${res.status})`);
}

export async function getCourseProgress(courseId: number, token: string): Promise<ModuleProgress[]> {
  const res = await fetch(`${API_BASE_URL}/me/courses/${courseId}/progress`, {
    headers: authHeaders(token),
  });
  return parseErrorOr(res, `Failed to load progress (${res.status})`);
}

export async function toggleCourseProgress(
  courseId: number,
  section: string,
  completed: boolean,
  token: string,
): Promise<void> {
  const res = await fetch(`${API_BASE_URL}/me/courses/${courseId}/progress`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...authHeaders(token) },
    body: JSON.stringify({ section, completed }),
  });
  await parseErrorOr(res, `Failed to update progress (${res.status})`);
}

export async function getWhatsNext(courseId: number, token: string): Promise<WhatsNextResponse> {
  const res = await fetch(`${API_BASE_URL}/me/courses/${courseId}/whats-next`, {
    headers: authHeaders(token),
  });
  return parseErrorOr(res, `Failed to load suggestions (${res.status})`);
}

// --- Human takeover: student-side polling -------------------------------
// Unauthenticated, keyed only by session_id -- same anonymous-session
// model /chat already uses. Called once a /chat response comes back with
// human_takeover: true, since a human's reply doesn't arrive synchronously
// the way the AI's does.

export interface PollMessage {
  id: number;
  sender: "assistant" | "admin";
  content: string;
}

export interface PollResponse {
  human_takeover_active: boolean;
  messages: PollMessage[];
}

export async function pollConversation(sessionId: string, afterId: number): Promise<PollResponse> {
  const res = await fetch(`${API_BASE_URL}/chat/${sessionId}/poll?after_id=${afterId}`);
  return parseErrorOr(res, `Failed to check for new messages (${res.status})`);
}

// --- Admin: live conversation monitoring + takeover ----------------------
// Separate identity/token from student auth (AdminAuthContext, not
// AuthContext) -- admin and student are different identity concepts.

export async function adminLogin(password: string): Promise<{ token: string }> {
  const res = await fetch(`${API_BASE_URL}/admin/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ password }),
  });
  return parseErrorOr(res, `Login failed (${res.status})`);
}

export async function getConversations(
  token: string,
  activeOnly = false,
): Promise<ConversationSummary[]> {
  const res = await fetch(`${API_BASE_URL}/admin/conversations?active_only=${activeOnly}`, {
    headers: authHeaders(token),
  });
  return parseErrorOr(res, `Failed to load conversations (${res.status})`);
}

export async function getConversation(sessionId: string, token: string): Promise<ConversationDetail> {
  const res = await fetch(`${API_BASE_URL}/admin/conversations/${sessionId}`, {
    headers: authHeaders(token),
  });
  return parseErrorOr(res, `Failed to load conversation (${res.status})`);
}

export async function takeoverConversation(sessionId: string, token: string): Promise<ConversationSummary> {
  const res = await fetch(`${API_BASE_URL}/admin/conversations/${sessionId}/takeover`, {
    method: "POST",
    headers: authHeaders(token),
  });
  return parseErrorOr(res, `Failed to take over conversation (${res.status})`);
}

export async function releaseConversation(sessionId: string, token: string): Promise<ConversationSummary> {
  const res = await fetch(`${API_BASE_URL}/admin/conversations/${sessionId}/release`, {
    method: "POST",
    headers: authHeaders(token),
  });
  return parseErrorOr(res, `Failed to release conversation (${res.status})`);
}

export async function sendAdminReply(sessionId: string, message: string, token: string): Promise<void> {
  const res = await fetch(`${API_BASE_URL}/admin/conversations/${sessionId}/reply`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...authHeaders(token) },
    body: JSON.stringify({ message }),
  });
  await parseErrorOr(res, `Failed to send reply (${res.status})`);
}
