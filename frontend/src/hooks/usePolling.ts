import { useEffect } from "react";

// This app's first use of interval-based polling anywhere -- introduced
// for the admin live-conversation feature, since no websocket/real-time
// infra exists in this stack. Calls `callback` immediately, then every
// `intervalMs` while `enabled`.
export function usePolling(callback: () => void, intervalMs: number, enabled = true) {
  useEffect(() => {
    if (!enabled) return;
    callback();
    const id = setInterval(callback, intervalMs);
    return () => clearInterval(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [intervalMs, enabled]);
}
