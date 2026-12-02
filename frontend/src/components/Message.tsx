import { useNavigate } from "react-router-dom";
import type { ChatMessage } from "../types";
import { renderMarkdown } from "../utils/markdown";
import { stashPendingRegistration } from "../utils/pendingRegistration";
import { textDirection } from "../utils/textDirection";
import BranchMapInline from "./BranchMapInline";
import VoiceMessage from "./VoiceMessage";

interface MessageProps {
  message: ChatMessage;
}

// Dev-only: shows the real transcript under a voice bubble so STT accuracy
// can be checked while testing. Never on for real students -- see types.ts's
// ChatMessage.isVoice docstring for why the transcript itself stays hidden.
const SHOW_VOICE_DEBUG = import.meta.env.VITE_DEBUG_VOICE === "true";

export default function Message({ message }: MessageProps) {
  const navigate = useNavigate();
  const isUser = message.role === "user";

  return (
    <>
      <div className={`message-row ${message.role}`}>
        <div className="message-avatar" aria-hidden="true">
          {isUser ? "S" : message.role === "system" ? "i" : "C"}
        </div>
        <div className="message-bubble" dir={message.isVoice ? "ltr" : textDirection(message.text)}>
          {message.isStaff && <span className="message-staff-tag">Staff</span>}
          {message.isVoice && message.voiceUrl ? (
            <VoiceMessage url={message.voiceUrl} />
          ) : (
            renderMarkdown(message.text)
          )}
          {message.branchMap && <BranchMapInline pins={message.branchMap} />}
        </div>
      </div>
      {message.isVoice && SHOW_VOICE_DEBUG && message.text && (
        <div className="voice-debug-caption" dir={textDirection(message.text)}>
          transcript (debug only): {message.text}
        </div>
      )}
      {message.registrationForm && (
        <div className="message-register-cta">
          <button
            type="button"
            className="btn-primary"
            onClick={() => {
              if (message.registrationForm) stashPendingRegistration(message.registrationForm);
              navigate("/register", { state: message.registrationForm });
            }}
          >
            Continue to registration
          </button>
        </div>
      )}
    </>
  );
}
