import { useEffect, useRef, useState } from "react";
import { WS_URL } from "../services/api.js";

/** Connects to a match room, reconnects with backoff, replays missed events, drops duplicates. */
export function useWebSocket(matchId, onEvent) {
  const [status, setStatus] = useState("reconnecting");
  const handler = useRef(onEvent);
  handler.current = onEvent;

  useEffect(() => {
    let socket, timer, attempt = 0, last = null, stopped = false;

    const connect = () => {
      const since = last === null ? "" : `?since=${last}`;
      socket = new WebSocket(`${WS_URL}/ws/matches/${matchId}${since}`);
      socket.onopen = () => { attempt = 0; setStatus("connected"); };
      socket.onmessage = (message) => {
        const event = JSON.parse(message.data);
        if (event.type === "error") return;
        if (event.type !== "match_snapshot" && last !== null) {
          if (event.sequence <= last) return;           // duplicate
          if (event.sequence > last + 1) return socket.close(); // gap: reconnect and replay
        }
        last = event.sequence;
        handler.current(event);
      };
      socket.onclose = () => {
        if (stopped) return;
        setStatus(attempt > 4 ? "disconnected" : "reconnecting");
        timer = setTimeout(connect, Math.min(1000 * 2 ** attempt++, 15000));
      };
    };

    connect();
    return () => { stopped = true; clearTimeout(timer); socket?.close(); };
  }, [matchId]);

  return status;
}
