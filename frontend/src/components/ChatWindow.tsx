import { useEffect, useRef } from "react";
import type { ChatMessage } from "../types";
import Message from "./Message";
import TypingIndicator from "./TypingIndicator";
import QuickActions from "./QuickActions";
import logoImage from "../assets/cis-college-logo.png";

interface ChatWindowProps {
  messages: ChatMessage[];
  isLoading: boolean;
  onQuickAction: (prompt: string) => void;
}

export default function ChatWindow({ messages, isLoading, onQuickAction }: ChatWindowProps) {
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages.length, isLoading]);

  if (messages.length === 0) {
    return (
      <div className="chat-scroll">
        <div className="chat-column">
          <div className="empty-state">
            <span className="logo-mark-wrap empty-state-mark-wrap">
              <img src={logoImage} alt="CIS College" className="empty-state-mark" />
            </span>
            <h1>Hi, I'm here to help you find the right course.</h1>
            <p>
              Ask me about pricing, course content, branches, or admissions -- or tell me what you're
              hoping to learn and I'll help you find a good fit.
            </p>
            <QuickActions onSelect={onQuickAction} />
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="chat-scroll">
      <div className="chat-column">
        {messages.map((message) => (
          <Message key={message.id} message={message} />
        ))}
        {isLoading && <TypingIndicator />}
        <div ref={bottomRef} />
      </div>
    </div>
  );
}
