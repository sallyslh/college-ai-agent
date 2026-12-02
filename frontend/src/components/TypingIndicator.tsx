export default function TypingIndicator() {
  return (
    <div className="message-row assistant" aria-live="polite" aria-label="Assistant is typing">
      <div className="message-avatar" aria-hidden="true">
        C
      </div>
      <div className="message-bubble">
        <span className="typing-dots">
          <span />
          <span />
          <span />
        </span>
      </div>
    </div>
  );
}
