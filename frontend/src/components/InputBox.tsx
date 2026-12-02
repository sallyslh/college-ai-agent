import { useEffect, useRef, useState, type KeyboardEvent, type PointerEvent as ReactPointerEvent } from "react";

interface InputBoxProps {
  onSend: (message: string) => void;
  onVoiceRecorded: (clip: Blob) => void;
  disabled: boolean;
}

function formatElapsed(totalSeconds: number): string {
  const m = Math.floor(totalSeconds / 60);
  const s = totalSeconds % 60;
  return `${m}:${s.toString().padStart(2, "0")}`;
}

// Real bug found via manual testing: a very short/accidental hold (a stray
// tap, or a release right as the mic starts) can capture next to no real
// audio -- Whisper isn't wrong to fail on that, there's genuinely nothing
// to transcribe. Below this threshold, treat release the same as an
// explicit cancel instead of sending a near-empty clip that can only ever
// come back empty or (worse) as a hallucinated word from near-silence.
const MIN_RECORDING_MS = 400;

export default function InputBox({ onSend, onVoiceRecorded, disabled }: InputBoxProps) {
  const [value, setValue] = useState("");
  const [isRecording, setIsRecording] = useState(false);
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  // A ref, not state -- read inside the recorder's onstop closure, which is
  // set up once in startRecording and would otherwise only ever see
  // whatever "cancelled" was at that moment (a stale-closure bug, same
  // class as Chat.tsx's lastSeenId ref).
  const cancelledRef = useRef(false);
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const startedAtRef = useRef(0);

  const stopTimer = () => {
    if (timerRef.current) {
      clearInterval(timerRef.current);
      timerRef.current = null;
    }
  };
  useEffect(() => stopTimer, []);

  const handleSend = () => {
    const trimmed = value.trim();
    if (!trimmed || disabled) return;
    onSend(trimmed);
    setValue("");
    if (textareaRef.current) {
      textareaRef.current.style.height = "auto";
    }
  };

  const handleKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const autoGrow = () => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 120)}px`;
  };

  // WhatsApp-style: hold the mic button to record, release to send, or hit
  // the cancel button while holding to discard instead. Pointer Events (not
  // separate mouse/touch handlers) plus setPointerCapture in
  // handlePointerDown means "release" is reliably detected on this same
  // button even if the finger/cursor drifted off it while held -- no
  // accidental cancel just from an imprecise hold.
  const startRecording = async () => {
    if (disabled || isRecording) return;
    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch {
      // Mic permission denied/unavailable -- nothing to record, stay silent
      // rather than block on an alert; the student can still just type.
      return;
    }

    const recorder = new MediaRecorder(stream);
    chunksRef.current = [];
    cancelledRef.current = false;
    recorder.ondataavailable = (e) => {
      if (e.data.size > 0) chunksRef.current.push(e.data);
    };
    recorder.onstop = () => {
      stream.getTracks().forEach((track) => track.stop());
      if (!cancelledRef.current) {
        const clip = new Blob(chunksRef.current, { type: recorder.mimeType });
        if (clip.size > 0) onVoiceRecorded(clip);
      }
    };

    mediaRecorderRef.current = recorder;
    recorder.start();
    startedAtRef.current = Date.now();
    setIsRecording(true);
    setElapsedSeconds(0);
    timerRef.current = setInterval(() => setElapsedSeconds((s) => s + 1), 1000);
  };

  const finishRecording = (cancel: boolean) => {
    if (!mediaRecorderRef.current) return;
    const heldMs = Date.now() - startedAtRef.current;
    cancelledRef.current = cancel || heldMs < MIN_RECORDING_MS;
    mediaRecorderRef.current.stop();
    mediaRecorderRef.current = null;
    stopTimer();
    setIsRecording(false);
  };

  const handleMicPointerDown = (e: ReactPointerEvent<HTMLButtonElement>) => {
    e.preventDefault();
    e.currentTarget.setPointerCapture(e.pointerId);
    startRecording();
  };

  return (
    <div className="input-bar-wrap">
      <div className="input-bar">
        {isRecording ? (
          <div className="recording-row">
            <button
              type="button"
              className="recording-cancel-button"
              onClick={() => finishRecording(true)}
              aria-label="Cancel recording"
            >
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden="true">
                <path d="M6 18L18 6M6 6l12 12" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
              </svg>
            </button>
            <span className="recording-indicator">
              <span className="recording-dot" />
              {formatElapsed(elapsedSeconds)}
            </span>
            <span className="recording-hint">Release to send</span>
          </div>
        ) : (
          <textarea
            ref={textareaRef}
            rows={1}
            value={value}
            placeholder="Ask about a course, price, branch, or admission..."
            disabled={disabled}
            onChange={(e) => {
              setValue(e.target.value);
              autoGrow();
            }}
            onKeyDown={handleKeyDown}
            aria-label="Message"
          />
        )}
        <button
          type="button"
          className={`mic-button${isRecording ? " recording" : ""}`}
          onPointerDown={handleMicPointerDown}
          onPointerUp={() => finishRecording(false)}
          onPointerCancel={() => finishRecording(true)}
          disabled={disabled && !isRecording}
          aria-label={isRecording ? "Release to send the voice message" : "Hold to record a voice message"}
        >
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden="true">
            <rect x="9" y="2" width="6" height="12" rx="3" fill="currentColor" />
            <path d="M5 11a7 7 0 0 0 14 0" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
            <path d="M12 18v3" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
          </svg>
        </button>
        {!isRecording && (
          <button
            type="button"
            className="send-button"
            onClick={handleSend}
            disabled={disabled || !value.trim()}
            aria-label="Send message"
          >
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <path d="M4 12L20 4L13 20L11 13L4 12Z" stroke="currentColor" strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" />
            </svg>
          </button>
        )}
      </div>
    </div>
  );
}
