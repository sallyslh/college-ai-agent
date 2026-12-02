import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useAdminAuth } from "../context/AdminAuthContext";
import { usePolling } from "../hooks/usePolling";
import * as api from "../services/api";
import type { ConversationDetail } from "../types";

const POLL_INTERVAL_MS = 4000;

export default function AdminConversationView() {
  const { sessionId } = useParams<{ sessionId: string }>();
  const { token } = useAdminAuth();
  const [conversation, setConversation] = useState<ConversationDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [replyText, setReplyText] = useState("");
  const [isSending, setIsSending] = useState(false);

  usePolling(() => {
    if (!token || !sessionId) return;
    api
      .getConversation(sessionId, token)
      .then(setConversation)
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load conversation."));
  }, POLL_INTERVAL_MS);

  const handleTakeover = async () => {
    if (!token || !sessionId) return;
    try {
      await api.takeoverConversation(sessionId, token);
      const detail = await api.getConversation(sessionId, token);
      setConversation(detail);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to take over.");
    }
  };

  const handleRelease = async () => {
    if (!token || !sessionId) return;
    try {
      await api.releaseConversation(sessionId, token);
      const detail = await api.getConversation(sessionId, token);
      setConversation(detail);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to release.");
    }
  };

  const handleReply = async () => {
    const trimmed = replyText.trim();
    if (!trimmed || !token || !sessionId) return;
    setIsSending(true);
    try {
      await api.sendAdminReply(sessionId, trimmed, token);
      setReplyText("");
      const detail = await api.getConversation(sessionId, token);
      setConversation(detail);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to send reply.");
    } finally {
      setIsSending(false);
    }
  };

  return (
    <div className="page-section">
      <div className="page-section-inner">
        <div className="page-section-head">
          <div className="page-section-eyebrow">
            <Link to="/admin/conversations">&larr; All conversations</Link>
          </div>
          <h1 className="page-title">
            {conversation?.student_name || `Anonymous — ${sessionId?.slice(0, 8)}`}
          </h1>
        </div>

        {error && <p className="page-error">{error}</p>}

        {conversation && (
          <>
            <div className="admin-conversation-transcript">
              {conversation.messages.map((m) => (
                <div key={m.id} className={`admin-message admin-message-${m.sender}`}>
                  <span className="admin-message-sender">
                    {m.sender === "student" ? "Student" : m.sender === "admin" ? "Admin (you)" : "AI Assistant"}
                  </span>
                  <p>{m.content}</p>
                </div>
              ))}
            </div>

            <div className="admin-conversation-controls">
              {conversation.human_takeover_active ? (
                <>
                  <div className="input-bar-wrap">
                    <div className="input-bar">
                      <textarea
                        rows={1}
                        value={replyText}
                        placeholder="Reply as admin..."
                        onChange={(e) => setReplyText(e.target.value)}
                        onKeyDown={(e) => {
                          if (e.key === "Enter" && !e.shiftKey) {
                            e.preventDefault();
                            handleReply();
                          }
                        }}
                        aria-label="Admin reply"
                      />
                      <button
                        type="button"
                        className="send-button"
                        onClick={handleReply}
                        disabled={isSending || !replyText.trim()}
                        aria-label="Send reply"
                      >
                        Send
                      </button>
                    </div>
                  </div>
                  <button type="button" className="btn-ghost" onClick={handleRelease}>
                    Release back to AI
                  </button>
                </>
              ) : (
                <button type="button" className="btn-primary" onClick={handleTakeover}>
                  Take over this conversation
                </button>
              )}
            </div>
          </>
        )}
      </div>
    </div>
  );
}
