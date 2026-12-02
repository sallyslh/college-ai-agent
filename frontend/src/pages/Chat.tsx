import { useEffect, useRef, useState } from "react";
import type { ChatMessage } from "../types";
import { pollConversation, sendMessage, transcribeAudio } from "../services/api";
import { getSessionId } from "../utils/session";
import { usePolling } from "../hooks/usePolling";
import ChatWindow from "../components/ChatWindow";
import InputBox from "../components/InputBox";

const POLL_INTERVAL_MS = 4000;

export default function Chat() {
  const [sessionId] = useState(getSessionId);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  // Once a staff member takes over, replies stop arriving synchronously
  // from POST /chat -- the page polls for them instead.
  const [isHumanMode, setIsHumanMode] = useState(false);
  // A ref, not state -- usePolling's interval closure is created once per
  // enabled/intervalMs change and would otherwise keep reading the
  // lastSeenId value from whenever polling started, never seeing later
  // updates (a classic stale-closure bug with setInterval).
  const lastSeenId = useRef(0);
  // Every voiceUrl (URL.createObjectURL) ever created this session, so they
  // can all be released on unmount -- the browser won't garbage-collect an
  // object URL on its own, and nothing else in this component's lifetime
  // ever revokes one (a voice bubble needs its URL valid for as long as the
  // conversation is on screen, so mid-session revocation isn't an option).
  const voiceUrlsRef = useRef<string[]>([]);
  useEffect(() => {
    return () => {
      voiceUrlsRef.current.forEach((url) => URL.revokeObjectURL(url));
    };
  }, []);

  usePolling(
    () => {
      pollConversation(sessionId, lastSeenId.current)
        .then((result) => {
          if (result.messages.length > 0) {
            setMessages((prev) => [
              ...prev,
              ...result.messages.map((m) => ({
                id: crypto.randomUUID(),
                role: "assistant" as const,
                text: m.content,
                isStaff: m.sender === "admin",
              })),
            ]);
            lastSeenId.current = result.messages[result.messages.length - 1].id;
          }
          if (!result.human_takeover_active) {
            setIsHumanMode(false);
          }
        })
        .catch(() => {
          // A transient poll failure isn't worth surfacing to the student --
          // it just tries again on the next interval.
        });
    },
    POLL_INTERVAL_MS,
    isHumanMode,
  );

  // Shared by both typed and voice turns, once the user's own bubble is
  // already in `messages` -- see handleSend/handleVoiceRecorded. Kept
  // separate from pushing that bubble so the bubble always renders before
  // isLoading flips true; see handleVoiceRecorded's own docstring for the
  // real bug this split fixes (the "bot is typing" indicator briefly
  // appearing before the student's own voice bubble did).
  const requestAgentReply = async (textForAgent: string) => {
    setIsLoading(true);

    try {
      const result = await sendMessage(sessionId, textForAgent);

      if (result.human_takeover) {
        if (!isHumanMode) {
          const noticeMessage: ChatMessage = {
            id: crypto.randomUUID(),
            role: "system",
            text: "A staff member is joining this conversation -- they'll reply here shortly.",
          };
          setMessages((prev) => [...prev, noticeMessage]);
        }
        setIsHumanMode(true);
      } else {
        const assistantMessage: ChatMessage = {
          id: crypto.randomUUID(),
          role: "assistant",
          text: result.response,
          registrationForm: result.registration_form ?? undefined,
          branchMap: result.branch_map ?? undefined,
        };
        setMessages((prev) => [...prev, assistantMessage]);
        // Keeps polling (if this session enters takeover later) from
        // re-delivering a reply already shown here synchronously.
        if (result.message_id !== null) {
          lastSeenId.current = result.message_id;
        }
      }
    } catch {
      const errorMessage: ChatMessage = {
        id: crypto.randomUUID(),
        role: "error",
        text: "I couldn't reach the server just now. Please check your connection and try again.",
      };
      setMessages((prev) => [...prev, errorMessage]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleSend = (text: string) => {
    setMessages((prev) => [...prev, { id: crypto.randomUUID(), role: "user", text }]);
    requestAgentReply(text);
  };

  // Recorded clip -> transcribed text, sent through the exact same agent
  // path as typed messages -- the agent never knows this turn was voice.
  //
  // The voice bubble is pushed FIRST, synchronously, using a local object
  // URL for the raw clip -- it needs no network round trip to render or be
  // playable. Real bug this fixes: the old version awaited transcribeAudio
  // (and set isLoading beforehand) before ever pushing the user's own
  // message, so the "bot is typing" indicator could visibly appear above
  // an empty space where the student's own just-sent voice message hadn't
  // rendered yet. Pushing the bubble before isLoading is ever set
  // guarantees it always appears first, regardless of how long
  // transcription or the agent call takes.
  const handleVoiceRecorded = async (clip: Blob) => {
    const messageId = crypto.randomUUID();
    const voiceUrl = URL.createObjectURL(clip);
    voiceUrlsRef.current.push(voiceUrl);
    setMessages((prev) => [...prev, { id: messageId, role: "user", text: "", isVoice: true, voiceUrl }]);
    setIsLoading(true);

    try {
      const { text } = await transcribeAudio(clip);
      // Fills in the real transcript once it's back -- only ever used to
      // drive the agent call and (in dev, VITE_DEBUG_VOICE) the debug
      // caption; the bubble itself already rendered from voiceUrl above
      // and never re-renders as text.
      setMessages((prev) => prev.map((m) => (m.id === messageId ? { ...m, text } : m)));
      await requestAgentReply(text);
    } catch {
      setIsLoading(false);
      const errorMessage: ChatMessage = {
        id: crypto.randomUUID(),
        role: "error",
        text: "I couldn't make out that voice message. Please try again.",
      };
      setMessages((prev) => [...prev, errorMessage]);
    }
  };

  return (
    <div className="chat-page">
      <ChatWindow messages={messages} isLoading={isLoading} onQuickAction={handleSend} />
      <InputBox onSend={handleSend} onVoiceRecorded={handleVoiceRecorded} disabled={isLoading} />
    </div>
  );
}
