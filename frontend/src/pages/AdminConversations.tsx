import { useState } from "react";
import { Link } from "react-router-dom";
import { useAdminAuth } from "../context/AdminAuthContext";
import { usePolling } from "../hooks/usePolling";
import * as api from "../services/api";
import type { ConversationSummary } from "../types";

const POLL_INTERVAL_MS = 7000;

function timeAgo(iso: string): string {
  const seconds = Math.floor((Date.now() - new Date(iso).getTime()) / 1000);
  if (seconds < 60) return "just now";
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  return `${Math.floor(hours / 24)}d ago`;
}

export default function AdminConversations() {
  const { token, logout } = useAdminAuth();
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [error, setError] = useState<string | null>(null);

  usePolling(() => {
    if (!token) return;
    api
      .getConversations(token)
      .then(setConversations)
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load conversations."));
  }, POLL_INTERVAL_MS);

  return (
    <div className="page-section">
      <div className="page-section-inner">
        <div className="page-section-head">
          <div className="page-section-eyebrow">Admin</div>
          <h1 className="page-title">Live conversations</h1>
          <p className="page-subtitle">Updates automatically every few seconds.</p>
        </div>

        {error && <p className="page-error">{error}</p>}

        {conversations.length === 0 && !error && (
          <p className="page-subtitle">No conversations yet.</p>
        )}

        <div className="admin-conversation-list">
          {conversations.map((c) => (
            <Link
              key={c.session_id}
              to={`/admin/conversations/${c.session_id}`}
              className="admin-conversation-row"
            >
              <div className="admin-conversation-row-main">
                <span className="admin-conversation-row-name">
                  {c.student_name || `Anonymous — ${c.session_id.slice(0, 8)}`}
                </span>
                <span className="admin-conversation-row-preview">{c.last_message_preview}</span>
              </div>
              <div className="admin-conversation-row-meta">
                <span
                  className={`admin-status-badge ${c.human_takeover_active ? "admin-status-human" : "admin-status-ai"}`}
                >
                  {c.human_takeover_active ? "Human" : "AI"}
                </span>
                <span className="admin-conversation-row-time">{timeAgo(c.updated_at)}</span>
              </div>
            </Link>
          ))}
        </div>

        <div className="page-section-footer">
          <button type="button" className="btn-ghost" onClick={logout}>
            Log out
          </button>
        </div>
      </div>
    </div>
  );
}
