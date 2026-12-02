export type MessageRole = "user" | "assistant" | "error" | "system";

export interface RegistrationFormData {
  // Optional now -- the form itself has a real course picker, so the
  // chat agent no longer has to already know the exact course before
  // opening it. Still pre-filled straight through when it does.
  course_name: string | null;
  price_usd: number | null;
  hours: number | null;
  course_type: string | null;
  branch_name: string | null;
}

export interface BranchMapPin {
  name: string;
  region: string | null;
  lat: number;
  lng: number;
}

export interface Student {
  id: number;
  full_name: string;
  email: string;
}

export interface AuthResponse {
  token: string;
  student: Student;
}

export interface ApplicationSummary {
  application_id: number;
  student_name: string;
  mobile_number: string;
  course: string | null;
  course_id: number | null;
  branch: string | null;
  course_fees: number | null;
  course_fees_after_discount: number | null;
  status: string;
}

// Self-reported, not staff-verified -- see student_module_progress.
export interface ModuleProgress {
  section: string;
  text: string;
  completed: boolean;
  completed_at: string | null;
}

export interface ChatMessage {
  id: string;
  role: MessageRole;
  text: string;
  registrationForm?: RegistrationFormData;
  branchMap?: BranchMapPin[];
  // True for a reply an admin typed during human takeover, so the
  // student can tell a real person answered rather than the AI.
  isStaff?: boolean;
  // True when this user turn came from a recorded voice message -- Message.tsx
  // renders it as a playable voice-note bubble instead of the transcribed
  // text (`text` is still the real transcript once transcription finishes,
  // still sent to the agent as normal input; the student just never sees it
  // rendered as words -- see VITE_DEBUG_VOICE for the one exception, a
  // dev-only caption for testing transcription accuracy).
  isVoice?: boolean;
  // Local object URL (URL.createObjectURL) for the raw recorded clip --
  // set synchronously the moment recording stops, so the bubble can render
  // and play back immediately without waiting on the transcribe/chat round
  // trip. Never sent to the backend; only ever valid in this browser tab.
  voiceUrl?: string;
}

export type DeliveryMode = "on_campus" | "online" | "on_campus_online";
export type CertificateType = "official_ministry" | "achievement";

export interface CourseSummary {
  id: number;
  name: string;
  category: string;
  hours: number;
  price_usd: number;
  delivery_mode: DeliveryMode;
  certificate_type: CertificateType;
  has_verified_content: boolean;
}

export interface OutlineModule {
  section: string | null;
  text: string;
}

export interface CourseOutline {
  modules: OutlineModule[];
  prerequisites: string[];
}

export interface CourseDetail extends CourseSummary {
  certificate_explanation: string | null;
  eligibility_notes: string | null;
  outline: CourseOutline | null;
}

export interface Branch {
  id: number;
  name: string;
  region: string | null;
  lat: number | null;
  lng: number | null;
}

// Mirrors services/recommendation.py's return shape exactly -- every field
// here is real: a real course that survived real hard filters (age,
// delivery), then a real reasoning step explaining why it fits. No
// client-side or model-generated score -- "reason" is the actual
// explanation, "matched_interest" is a real fact computed from the
// student's real category pick, not the model's own claim.
export interface RecommendationCandidate {
  id: number;
  name: string;
  category: string | null;
  hours: number;
  price_usd: number;
  delivery_mode: DeliveryMode;
  certificate_type: CertificateType;
  reason: string;
  // true/false only when the student picked a real interest category;
  // null when they didn't pick one at all (the question doesn't apply).
  matched_interest: boolean | null;
  potential_issues: string[];
}

export interface ExcludedCourse {
  name: string;
  reason: string;
}

export interface RecommendationResult {
  recommended_course: string | null;
  alternative_courses: string[];
  reason: string | null;
  potential_issues: string[];
  required_followup: string[];
  candidates: RecommendationCandidate[];
  excluded: ExcludedCourse[];
}

export interface WhatsNextResponse {
  source: "prerequisite" | "recommended";
  courses: CourseSummary[];
}

// Admin live-chat monitoring -- mirrors app/api/admin.py's real response
// shapes. Independent of Agno's own session memory; this is the app-owned
// transcript table (conversation_sessions/conversation_messages).
export type ConversationMessageSender = "student" | "assistant" | "admin";

export interface ConversationSummary {
  session_id: string;
  student_name: string | null;
  mobile_number: string | null;
  human_takeover_active: boolean;
  taken_over_by: string | null;
  created_at: string;
  updated_at: string;
  last_message_preview: string | null;
}

export interface ConversationMessageOut {
  id: number;
  sender: ConversationMessageSender;
  content: string;
  created_at: string;
}

export interface ConversationDetail {
  session_id: string;
  student_name: string | null;
  mobile_number: string | null;
  human_takeover_active: boolean;
  taken_over_by: string | null;
  messages: ConversationMessageOut[];
}
