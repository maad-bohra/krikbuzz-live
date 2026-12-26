import { useEffect, useMemo, useRef, useState } from "react";
import { useAuth } from "../../hooks/useAuth.js";
import api, { errorMessage } from "../../services/api.js";

const time = (iso) => new Date(iso).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });

export default function ChatPanel({ live, removed }) {
  const { user } = useAuth();
  const [history, setHistory] = useState([]);
  const [older, setOlder] = useState(null);
  const [text, setText] = useState("");
  const [error, setError] = useState("");
  const box = useRef(null);
  const stick = useRef(true);

  const load = (before) =>
    api.get("/matches/demo/chat", { params: { limit: 30, before } }).then((res) => {
      const items = [...res.data.items].reverse();
      setHistory((h) => (before ? [...items, ...h] : items));
      setOlder(res.data.next_before);
    });
  useEffect(() => { load().catch(() => {}); }, []);

  const messages = useMemo(() => {
    const seen = new Set();
    return [...history, ...live].filter((m) => !removed.includes(m.id) && !seen.has(m.id) && seen.add(m.id));
  }, [history, live, removed]);

  useEffect(() => {  // follow new messages, unless the reader scrolled up
    const el = box.current;
    if (el && stick.current) el.scrollTop = el.scrollHeight;
  }, [messages.length]);

  const send = async (e) => {
    e.preventDefault();
    if (!text.trim()) return;
    setError("");
    try {
      await api.post("/matches/demo/chat", { message: text });
      setText("");
      stick.current = true;
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  return (
    <div className="pt-5">
      <div ref={box} className="h-80 space-y-4 overflow-y-auto pr-1"
        onScroll={(e) => { const el = e.target; stick.current = el.scrollHeight - el.scrollTop - el.clientHeight < 60; }}>
        {older && <button onClick={() => { stick.current = false; load(older); }} className="text-sm underline">Load older messages</button>}
        {messages.length === 0 && <p className="text-fade">No messages yet. Say something about the match.</p>}
        {messages.map((m) => (
          <div key={m.id}>
            <p className="text-sm">
              <b className={`text-base ${m.user === user.username ? "text-boundary" : ""}`}>{m.user}</b>
              <span className="ml-2 text-fade">{time(m.created_at)}</span>
              {user.role === "admin" && (
                <button className="ml-2 text-wicket underline"
                  onClick={() => api.delete(`/admin/chat/${m.id}`).catch((err) => setError(errorMessage(err)))}>Remove</button>
              )}
            </p>
            <p>{m.message}</p>
          </div>
        ))}
      </div>
      <form onSubmit={send} className="mt-4 flex gap-3">
        <input aria-label="Message" value={text} onChange={(e) => setText(e.target.value)} maxLength={500}
          placeholder="Type a message" className="h-11 min-w-0 flex-1 rounded border border-line bg-white px-3" />
        <button className="h-11 rounded bg-pitch px-5 font-semibold text-white">Send</button>
      </form>
      {error && <p role="alert" className="mt-2 text-sm text-wicket">{error}</p>}
    </div>
  );
}
